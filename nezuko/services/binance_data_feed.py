"""
Binance WebSocket Data Feed for Nezuko Paper Trading.

Streams real-time 1m kline (candle) data from Binance via WebSocket.
Supports both Futures and Spot markets. Converts Binance kline events
into Nezuko's internal candle format: [timestamp, open, close, high, low, volume].
"""

import asyncio
import json
import time
import logging
from typing import Callable, Dict, List, Optional, Set
from dataclasses import dataclass, field

import numpy as np

logger = logging.getLogger('nezuko.binance_feed')

# Binance WebSocket endpoints
BINANCE_FUTURES_WS = 'wss://fstream.binance.com/ws'
BINANCE_FUTURES_WS_TESTNET = 'wss://stream.binancefuture.com/ws'
BINANCE_SPOT_WS = 'wss://stream.binance.com:9443/ws'

# Binance REST endpoints (for initial candle warmup)
BINANCE_FUTURES_REST = 'https://fapi.binance.com'
BINANCE_FUTURES_REST_TESTNET = 'https://testnet.binancefuture.com'
BINANCE_SPOT_REST = 'https://api.binance.com'


@dataclass
class CandleBuffer:
    """Tracks the current forming candle for a symbol."""
    symbol: str
    timestamp: int = 0
    open: float = 0.0
    high: float = 0.0
    low: float = 0.0
    close: float = 0.0
    volume: float = 0.0
    is_closed: bool = False


class BinanceDataFeed:
    """
    Streams real-time 1m candles from Binance WebSocket.

    Usage:
        feed = BinanceDataFeed(
            exchange_type='futures',
            on_candle_close=my_callback,
            symbols=['BTC-USDT', 'ETH-USDT']
        )
        await feed.start()
        # ... later
        await feed.stop()
    """

    def __init__(
        self,
        exchange_type: str = 'futures',
        on_candle_close: Optional[Callable] = None,
        on_candle_update: Optional[Callable] = None,
        symbols: Optional[List[str]] = None,
        testnet: bool = False,
    ):
        """
        Args:
            exchange_type: 'futures' or 'spot'
            on_candle_close: Callback(symbol, candle_array) called when a 1m candle closes
            on_candle_update: Callback(symbol, candle_array) called on every kline update (optional)
            symbols: List of symbols in Nezuko format (e.g., 'BTC-USDT')
            testnet: Use Binance testnet endpoints
        """
        self.exchange_type = exchange_type.lower()
        self.on_candle_close = on_candle_close
        self.on_candle_update = on_candle_update
        self.symbols: Set[str] = set(symbols or [])
        self.testnet = testnet

        self._ws = None
        self._running = False
        self._reconnect_delay = 1  # seconds, doubles on failure
        self._max_reconnect_delay = 60
        self._candle_buffers: Dict[str, CandleBuffer] = {}
        self._task: Optional[asyncio.Task] = None
        self._last_pong = 0

    @property
    def ws_url(self) -> str:
        """Get the appropriate WebSocket URL."""
        if self.exchange_type == 'futures':
            if self.testnet:
                return BINANCE_FUTURES_WS_TESTNET
            return BINANCE_FUTURES_WS
        return BINANCE_SPOT_WS

    @property
    def rest_url(self) -> str:
        """Get the appropriate REST API URL."""
        if self.exchange_type == 'futures':
            if self.testnet:
                return BINANCE_FUTURES_REST_TESTNET
            return BINANCE_FUTURES_REST
        return BINANCE_SPOT_REST

    def _to_binance_symbol(self, symbol: str) -> str:
        """Convert Nezuko symbol format to Binance format. BTC-USDT -> btcusdt"""
        return symbol.replace('-', '').lower()

    def _to_nezuko_symbol(self, binance_symbol: str) -> str:
        """Convert Binance symbol to Nezuko format. BTCUSDT -> BTC-USDT"""
        # Common quote currencies (check longest first)
        for quote in ['USDT', 'BUSD', 'USDC', 'BTC', 'ETH', 'BNB']:
            upper = binance_symbol.upper()
            if upper.endswith(quote):
                base = upper[:-len(quote)]
                return f'{base}-{quote}'
        return binance_symbol.upper()

    def _build_stream_url(self) -> str:
        """Build the combined stream URL for all subscribed symbols."""
        if not self.symbols:
            raise ValueError("No symbols subscribed")

        streams = []
        for sym in self.symbols:
            binance_sym = self._to_binance_symbol(sym)
            streams.append(f'{binance_sym}@kline_1m')

        if len(streams) == 1:
            return f'{self.ws_url}/{streams[0]}'

        # Combined stream
        stream_str = '/'.join(streams)
        base = self.ws_url.replace('/ws', '/stream')
        return f'{base}?streams={stream_str}'

    def _parse_kline(self, data: dict) -> Optional[CandleBuffer]:
        """Parse a Binance kline WebSocket event into a CandleBuffer."""
        try:
            # Handle both single and combined stream formats
            if 'stream' in data:
                kline_data = data['data']['k']
            elif 'k' in data:
                kline_data = data['k']
            else:
                return None

            symbol = self._to_nezuko_symbol(kline_data['s'])
            return CandleBuffer(
                symbol=symbol,
                timestamp=kline_data['t'],  # kline open time
                open=float(kline_data['o']),
                high=float(kline_data['h']),
                low=float(kline_data['l']),
                close=float(kline_data['c']),
                volume=float(kline_data['v']),
                is_closed=kline_data['x'],  # is this kline closed?
            )
        except (KeyError, ValueError, TypeError) as e:
            logger.warning(f'Failed to parse kline: {e}')
            return None

    def candle_to_array(self, candle: CandleBuffer) -> np.ndarray:
        """Convert CandleBuffer to Nezuko's candle format: [timestamp, open, close, high, low, volume]"""
        return np.array([
            candle.timestamp,
            candle.open,
            candle.close,
            candle.high,
            candle.low,
            candle.volume,
        ], dtype=np.float64)

    async def fetch_warmup_candles(self, symbol: str, count: int = 240) -> np.ndarray:
        """
        Fetch historical 1m candles from Binance REST API for warmup.

        Args:
            symbol: Symbol in Nezuko format (e.g., 'BTC-USDT')
            count: Number of candles to fetch (max 1500)

        Returns:
            np.ndarray with shape (N, 6): [timestamp, open, close, high, low, volume]
        """
        import aiohttp

        binance_sym = self._to_binance_symbol(symbol).upper()
        if self.exchange_type == 'futures':
            endpoint = f'{self.rest_url}/fapi/v1/klines'
        else:
            endpoint = f'{self.rest_url}/api/v3/klines'

        params = {
            'symbol': binance_sym,
            'interval': '1m',
            'limit': min(count, 1500),
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(endpoint, params=params) as resp:
                    if resp.status != 200:
                        text = await resp.text()
                        logger.error(f'Warmup candles fetch failed ({resp.status}): {text}')
                        return np.array([])

                    data = await resp.json()

            # Binance kline format: [open_time, open, high, low, close, volume, ...]
            candles = []
            for k in data:
                candles.append([
                    int(k[0]),       # timestamp (open time)
                    float(k[1]),     # open
                    float(k[4]),     # close (Nezuko format: index 2)
                    float(k[2]),     # high (Nezuko format: index 3)
                    float(k[3]),     # low (Nezuko format: index 4)
                    float(k[5]),     # volume (Nezuko format: index 5)
                ])

            return np.array(candles, dtype=np.float64) if candles else np.array([])

        except Exception as e:
            logger.error(f'Error fetching warmup candles for {symbol}: {e}')
            return np.array([])

    async def start(self):
        """Start the WebSocket connection and begin streaming."""
        if self._running:
            logger.warning('Data feed already running')
            return

        self._running = True
        self._task = asyncio.create_task(self._run_loop())
        logger.info(f'Binance data feed started for {self.symbols}')

    async def stop(self):
        """Stop the WebSocket connection."""
        self._running = False
        if self._ws:
            try:
                await self._ws.close()
            except Exception:
                pass
            self._ws = None

        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

        logger.info('Binance data feed stopped')

    async def _run_loop(self):
        """Main connection loop with auto-reconnect."""
        import websockets

        while self._running:
            try:
                url = self._build_stream_url()
                logger.info(f'Connecting to {url}')

                async with websockets.connect(
                    url,
                    ping_interval=20,
                    ping_timeout=10,
                    close_timeout=5,
                    max_size=2**20,  # 1MB max message
                ) as ws:
                    self._ws = ws
                    self._reconnect_delay = 1  # reset on success
                    self._last_pong = time.time()
                    logger.info('Connected to Binance WebSocket')

                    async for message in ws:
                        if not self._running:
                            break

                        try:
                            data = json.loads(message)
                            await self._handle_message(data)
                        except json.JSONDecodeError:
                            logger.warning(f'Invalid JSON: {message[:100]}')
                        except Exception as e:
                            logger.error(f'Error handling message: {e}')

            except asyncio.CancelledError:
                break
            except Exception as e:
                if self._running:
                    logger.warning(f'WebSocket disconnected: {e}. Reconnecting in {self._reconnect_delay}s...')
                    await asyncio.sleep(self._reconnect_delay)
                    self._reconnect_delay = min(self._reconnect_delay * 2, self._max_reconnect_delay)

        self._ws = None

    async def _handle_message(self, data: dict):
        """Process a WebSocket message."""
        candle = self._parse_kline(data)
        if candle is None:
            return

        # Update buffer
        self._candle_buffers[candle.symbol] = candle

        # Call update callback (every tick)
        if self.on_candle_update:
            arr = self.candle_to_array(candle)
            try:
                if asyncio.iscoroutinefunction(self.on_candle_update):
                    await self.on_candle_update(candle.symbol, arr)
                else:
                    self.on_candle_update(candle.symbol, arr)
            except Exception as e:
                logger.error(f'Error in on_candle_update callback: {e}')

        # Call close callback when candle is complete
        if candle.is_closed and self.on_candle_close:
            arr = self.candle_to_array(candle)
            try:
                if asyncio.iscoroutinefunction(self.on_candle_close):
                    await self.on_candle_close(candle.symbol, arr)
                else:
                    self.on_candle_close(candle.symbol, arr)
            except Exception as e:
                logger.error(f'Error in on_candle_close callback: {e}')

    def add_symbol(self, symbol: str):
        """Add a symbol to stream. Requires restart to take effect."""
        self.symbols.add(symbol)

    def remove_symbol(self, symbol: str):
        """Remove a symbol from stream. Requires restart to take effect."""
        self.symbols.discard(symbol)

    @property
    def is_connected(self) -> bool:
        """Check if WebSocket is currently connected."""
        return self._ws is not None and self._running

    @property
    def subscribed_symbols(self) -> List[str]:
        """Get list of subscribed symbols."""
        return list(self.symbols)

    def get_current_price(self, symbol: str) -> Optional[float]:
        """Get the latest price for a symbol from the buffer."""
        buf = self._candle_buffers.get(symbol)
        return buf.close if buf else None


class MockDataFeed(BinanceDataFeed):
    """
    Generates synthetic random walk data for testing when Binance is unreachable.
    """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._prices = {s: 50000.0 + i*1000 for i, s in enumerate(self.symbols)}
        self._volatility = 0.001 # 0.1% move per tick
        
    async def _run_loop(self):
        """Generate fake candles."""
        logger.info(f"Starting Mock Data Feed for {self.symbols}")
        
        # Create initial buffers
        for sym in self.symbols:
            self._candle_buffers[sym] = CandleBuffer(
                symbol=sym,
                timestamp=int(time.time() * 1000),
                open=self._prices[sym],
                high=self._prices[sym],
                low=self._prices[sym],
                close=self._prices[sym],
                volume=0
            )
            
        while self._running:
            await asyncio.sleep(1) # 1 sec update interval
            
            for sym in self.symbols:
                # Random walk
                change = np.random.normal(0, self._volatility)
                price = self._prices[sym] * (1 + change)
                self._prices[sym] = price
                
                # Update buffer
                buf = self._candle_buffers[sym]
                buf.close = price
                buf.high = max(buf.high, price)
                buf.low = min(buf.low, price)
                buf.volume += abs(change * 1000)
                
                # Check for candle close (every 60s)
                # For mock, we'll just close it every 60 simul-seconds or real seconds?
                # Let's use real time
                now = int(time.time() * 1000)
                is_closed = now // 60000 > buf.timestamp // 60000
                
                if is_closed:
                    # Finalize old candle
                    buf.is_closed = True
                    await self._handle_mock_update(sym, buf)
                    
                    # Start new candle
                    self._candle_buffers[sym] = CandleBuffer(
                        symbol=sym,
                        timestamp=now - (now % 60000),
                        open=price,
                        high=price,
                        low=price,
                        close=price,
                        volume=0
                    )
                else:
                    buf.timestamp = now - (now % 60000)
                    buf.is_closed = False
                    await self._handle_mock_update(sym, buf)

    async def _handle_mock_update(self, symbol, buf):
        # Call update callback
        if self.on_candle_update:
            arr = self.candle_to_array(buf)
            try:
                if asyncio.iscoroutinefunction(self.on_candle_update):
                    await self.on_candle_update(symbol, arr)
                else:
                    self.on_candle_update(symbol, arr)
            except Exception:
                pass

        # Call close callback
        if buf.is_closed and self.on_candle_close:
            arr = self.candle_to_array(buf)
            try:
                if asyncio.iscoroutinefunction(self.on_candle_close):
                    await self.on_candle_close(symbol, arr)
                else:
                    self.on_candle_close(symbol, arr)
            except Exception:
                pass
                
    async def fetch_warmup_candles(self, symbol: str, count: int = 240) -> np.ndarray:
        """Generate fake warmup candles."""
        # Generate random walk back in time
        candles = []
        price = 50000.0
        now = int(time.time() * 1000)
        
        for i in range(count):
            ts = now - (count - i) * 60000
            change = np.random.normal(0, 0.002)
            open_p = price
            close_p = price * (1 + change)
            high_p = max(open_p, close_p) * (1 + abs(np.random.normal(0, 0.001)))
            low_p = min(open_p, close_p) * (1 - abs(np.random.normal(0, 0.001)))
            vol = abs(change * 100000)
            
            candles.append([ts, open_p, close_p, high_p, low_p, vol])
            price = close_p
            
        return np.array(candles)
