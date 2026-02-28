import asyncio
import time
import traceback
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum
import numpy as np

import nezuko.helpers as nh
from nezuko.config import config
from nezuko.models import Route
from nezuko.routes import router
from nezuko.services import candle_service, order_service, logger, exchange_service, position_service
from nezuko.store import store
from nezuko.services.binance_data_feed import BinanceDataFeed
from nezuko.services.ws_manager import ws_manager


class TradingState(Enum):
    """Enum for live trading session states."""
    IDLE = "idle"
    INITIALIZING = "initializing"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPING = "stopping"
    STOPPED = "stopped"
    ERROR = "error"


@dataclass
class TradeStats:
    """Track statistics during live trading session."""
    total_trades: int = 0
    winning_trades: int = 0
    losing_trades: int = 0
    total_pnl: float = 0.0
    total_fees: float = 0.0
    largest_win: float = 0.0
    largest_loss: float = 0.0
    start_time: int = field(default_factory=lambda: int(time.time() * 1000))
    last_trade_time: int = 0
    

class LiveMode:
    def __init__(self, routes: List[Dict], data_routes: List[Dict] = None, paper_mode: bool = True, live_config: Dict = None):
        self.paper_mode = paper_mode
        self.is_running = False
        self.exception_raised = False
        self.state = TradingState.IDLE
        self.stats = TradeStats()
        self._error_message = None
        self._on_position_open: Optional[Callable] = None
        self._on_position_close: Optional[Callable] = None
        self._on_order_placed: Optional[Callable] = None
        self._on_order_filled: Optional[Callable] = None
        
        # Clear cached config to avoid stale values from backtest sessions
        nh.CACHED_CONFIG.clear()
        
        # Update config if provided
        if live_config:
            # Deep update logic simplified
            for k, v in live_config.items():
                if k in config['env'] and isinstance(config['env'][k], dict) and isinstance(v, dict):
                    config['env'][k].update(v)
                else:
                    # simplistic update for nested 'exchanges' keys
                    if k == 'exchanges':
                         if 'exchanges' not in config['env']: config['env']['exchanges'] = {}
                         config['env']['exchanges'].update(v)
                    else:
                        config['env'][k] = v

        # Initialize router (expects list of dicts)
        router.initiate(routes, data_routes or [])
        
        # Use the initialized Route objects from the router
        self.routes = router.routes
        self.data_routes = router.data_routes
        
        # Ensure all required exchange config fields exist with sensible defaults
        for exchange_name in config['app']['considering_exchanges']:
            if exchange_name not in config['env'].get('exchanges', {}):
                config['env']['exchanges'] = config['env'].get('exchanges', {})
                config['env']['exchanges'][exchange_name] = {}
            exc_cfg = config['env']['exchanges'][exchange_name]
            exc_cfg.setdefault('balance', 10000)
            exc_cfg.setdefault('fee', 0.0004)
            # Detect from exchange name
            if 'futures' in exchange_name.lower() or 'perpetual' in exchange_name.lower():
                exc_cfg.setdefault('type', 'futures')
                exc_cfg.setdefault('futures_leverage_mode', 'cross')
                exc_cfg.setdefault('futures_leverage', 2)
            else:
                exc_cfg.setdefault('type', 'spot')
        
        # Initialize Exchange State (creates SpotExchange/FuturesExchange in store)
        # This setup allows FuturesExchange to handle accounting (margin, balance)
        exchange_service.initialize_exchanges_state()
        
        # Initialize data feed
        trading_symbols = [r.symbol for r in self.routes]
        data_symbols = [r.symbol for r in self.data_routes]
        all_symbols = list(set(trading_symbols + data_symbols))
        
        # Detect exchange type from first route (all routes must be same exchange/type)
        if not self.routes:
            raise ValueError("No trading routes provided")
            
        first_route = self.routes[0]
        # Simplification: assume futures for now if not specified in config
        # In real app, we'd check config['env']['exchanges'][first_route.exchange]['type']
        exchange_type = 'futures' 
        
        if self.paper_mode and config['env'].get('use_mock_data', False):
            logger.info("Using Mock Data Feed (random walk)")
            from nezuko.services.binance_data_feed import MockDataFeed
            self.data_feed = MockDataFeed(
                exchange_type=exchange_type,
                symbols=all_symbols,
                on_candle_close=self.on_candle_close,
                on_candle_update=self.on_candle_update
            )
        else:
            self.data_feed = BinanceDataFeed(
                exchange_type=exchange_type,
                symbols=all_symbols,
                on_candle_close=self.on_candle_close,
                on_candle_update=self.on_candle_update
            )
        
        logger.info(f"LiveMode initialized (mode={'PAPER' if self.paper_mode else 'REAL'})")
        self.state = TradingState.IDLE
    async def start(self):
        """Start the live trading session."""
        if self.is_running:
            logger.warning("Live session already running")
            return
            
        try:
            self.state = TradingState.INITIALIZING
            self.is_running = True
            
            logger.info(f"Starting Live Mode ({'PAPER' if self.paper_mode else 'REAL'})")
            
            # 1. Load Warmup Candles
            await self._load_warmup_candles()
            
            # 2. Initialize Strategies
            for r in router.routes:
                try:
                    r.strategy._init_objects()
                    logger.info(f"Initialized strategy for {r.symbol} on {r.timeframe}")
                except Exception as e:
                    logger.error(f"Failed to initialize strategy for {r.symbol}: {e}")
                    raise
            
            # 3. Start Data Feed
            await self.data_feed.start()
            logger.info("Data feed started successfully")
            
            # 4. Notify UI
            self.state = TradingState.RUNNING
            await self._broadcast_status('started')
            
            logger.info("Live trading session started successfully")
            
            # Keep running until stopped
            while self.is_running and self.state == TradingState.RUNNING:
                await asyncio.sleep(1)
                
        except Exception as e:
            self.exception_raised = True
            self._error_message = str(e)
            self.state = TradingState.ERROR
            logger.error(f"Error starting live session: {e}")
            logger.error(traceback.format_exc())
            await self._broadcast_status('error', error=str(e))
            raise
            
    async def stop(self):
        """Stop the live trading session gracefully."""
        if not self.is_running:
            return
            
        logger.info("Stopping live trading session...")
        self.state = TradingState.STOPPING
        self.is_running = False
        
        try:
            # 1. Stop data feed
            if self.data_feed:
                await self.data_feed.stop()
            
            # 2. Terminate strategies
            for r in router.routes:
                try:
                    r.strategy._terminate()
                except Exception as e:
                    logger.error(f"Error terminating strategy for {r.symbol}: {e}")
            
            # 3. Close any open positions (optional)
            # await self._close_all_positions()
            
            self.state = TradingState.STOPPED
            logger.info("Live Mode Stopped")
            await self._broadcast_status('stopped')
            
        except Exception as e:
            self.state = TradingState.ERROR
            self._error_message = str(e)
            logger.error(f"Error stopping live session: {e}")
            logger.error(traceback.format_exc())
            await self._broadcast_status('error', error=str(e))
    
    async def pause(self):
        """Pause live trading (orders won't be executed but data feed continues)."""
        if self.state != TradingState.RUNNING:
            logger.warning(f"Cannot pause from {self.state.value} state")
            return
        
        self.state = TradingState.PAUSED
        logger.info("Live trading paused")
        await self._broadcast_status('paused')
    
    async def resume(self):
        """Resume paused live trading."""
        if self.state != TradingState.PAUSED:
            logger.warning(f"Cannot resume from {self.state.value} state")
            return
        
        self.state = TradingState.RUNNING
        logger.info("Live trading resumed")
        await self._broadcast_status('resumed')

    async def _load_warmup_candles(self):
        """Fetch historical candles to warmup indicators."""
        logger.info("Fetching warmup candles...")
        
        # Group by symbol to avoid duplicate fetches
        symbols = set([r.symbol for r in self.routes] + [r.symbol for r in self.data_routes])
        
        for symbol in symbols:
            # Fetch 1m candles (enough for max warmup period)
            # Basic assumption: 1000 candles is enough for most indicators
            candles = await self.data_feed.fetch_warmup_candles(symbol, count=1000)
            
            if len(candles) == 0:
                logger.error(f"Failed to fetch warmup candles for {symbol}")
                continue
                
            # Add to store (historical=True prevents execution)
            # We assume Binance data is for the exchange in the route
            exchange = self.routes[0].exchange 
            
            # Add 1m candles
            candle_service.add_multiple_1m_candles(candles, exchange, symbol)
            
            # Generate higher timeframes
            for timeframe in config['app']['considering_timeframes']:
                if timeframe == '1m':
                    continue
                
                # Logic to generate higher TF candles from 1m
                # This mirrors backtest_mode logic
                pass 
                
        logger.info("Warmup complete")

    async def on_candle_close(self, symbol: str, candle: np.ndarray):
        """Called when a 1m candle closes."""
        if not self.is_running:
            return

        # 1. Update Time
        # candle[0] is open time. current time is close time + small buffer
        current_time = int(candle[0]) + 60000 
        store.app.time = current_time
        
        exchange = self.routes[0].exchange # Simplification
        
        # 2. Add Candle to Store
        # This will also generate higher TF candles and update indicators
        candle_service.add_candle(
            candle, 
            exchange, 
            symbol, 
            '1m', 
            with_execution=False, 
            with_generation=True
        )
        
        # 3. Execute Strategies
        # We iterate through routes and check if this symbol/timeframe update triggers a strategy step
        for r in router.routes:
            if r.symbol != symbol:
                continue
                
            # Check if it's time to execute for this route's timeframe
            # (Logic simplified: if 1m closes, we check if higher TF also closed)
            # candle_service.add_candle handles the logic of generating H-TF candles
            # We need to know if the H-TF candle for this route was just closed/generated
            
            # Simple check: is current time divisible by timeframe in minutes?
            tf_minutes = nh.timeframe_to_one_minutes(r.timeframe)
            if (current_time // 60000) % tf_minutes == 0:
                try:
                    r.strategy._execute()
                except Exception as e:
                    logger.error(f"Strategy execution error: {e}")
                    logger.error(traceback.format_exc())
            
            # 4. Update Orders (Paper Simulation)
            if self.paper_mode:
                 # Check for fills against the JUST CLOSED candle
                 # In real live trading for backtesting engines, we usually check fills on every ticker tick
                 # But for 1m closing check, we can check High/Low of the candle
                 self._simulate_paper_fills(r, candle)

            # 5. Update Orders (Real Exchange)
            else:
                order_service.update_active_orders(r.exchange, r.symbol)

        # 6. Push UI Update
        await self._broadcast_status('running')

    async def on_candle_update(self, symbol: str, candle: np.ndarray):
        """Called on every live 1m kline update (ticker)."""
        if not self.is_running:
            return
            
        # For paper trading, we can simulate fills on every tick!
        # This makes it much more realistic than just close-time checking
        if self.paper_mode:
            for r in router.routes:
                if r.symbol == symbol:
                    self._simulate_paper_fills(r, candle)

    def _simulate_paper_fills(self, route, candle):
        """
        Simulate order fills based on current price/candle with realistic slippage.
        Candle format: [timestamp, open, close, high, low, volume]
        """
        # Get active orders from store for this route
        orders = store.orders.get_active_orders(route.exchange, route.symbol)
        if not orders:
            return
            
        current_price = candle[2]  # Close price (current price in forming candle)
        low_price = candle[4]
        high_price = candle[3]
        
        # Get slippage config (default 0.001 = 0.1%)
        slippage = config['env'].get('paper_trading', {}).get('slippage', 0.001)
        
        for order in orders:
            fill_price = None
            filled = False
            
            # LIMIT ORDER LOGIC
            if order.type == 'LIMIT':
                # Buy Limit: fill if Low <= Price
                if order.side == 'buy':
                    if low_price <= order.price:
                        # Apply slippage (negative for buys)
                        fill_price = order.price * (1 - slippage)
                        filled = True
                # Sell Limit: fill if High >= Price
                elif order.side == 'sell':
                    if high_price >= order.price:
                        # Apply slippage (positive for sells)
                        fill_price = order.price * (1 + slippage)
                        filled = True
                        
            # MARKET ORDER LOGIC
            elif order.type == 'MARKET':
                # Market orders fill immediately at current price with slippage
                if order.side == 'buy':
                    fill_price = current_price * (1 + slippage)
                else:
                    fill_price = current_price * (1 - slippage)
                filled = True
                        
            # STOP ORDER LOGIC
            elif order.type == 'STOP':
                # Buy Stop: trigger if High >= Price
                if order.side == 'buy':
                    if high_price >= order.price:
                        fill_price = order.price * (1 + slippage)
                        filled = True
                # Sell Stop: trigger if Low <= Price
                elif order.side == 'sell':
                    if low_price <= order.price:
                        fill_price = order.price * (1 - slippage)
                        filled = True
            
            if filled and fill_price:
                self._fill_order(order, fill_price, route)

    def _fill_order(self, order, fill_price: float, route):
        """Execute a paper fill and update trading statistics."""
        try:
            # Update order status
            order.status = 'EXECUTED'
            order.filled_qty = order.qty
            order.executed_at = int(time.time() * 1000)
            order.price = fill_price
            
            # Calculate fees
            fee_amount = order.qty * fill_price * config['env']['exchanges'][route.exchange].get('fee', 0.0004)
            
            # Notify order service to handle position update/PnL
            order_service.execute_order(order)
            
            # Update stats
            self.stats.total_trades += 1
            self.stats.total_fees += fee_amount
            self.stats.last_trade_time = int(time.time() * 1000)
            
            # Call callback if registered
            if self._on_order_filled:
                self._on_order_filled(order, fill_price)
            
            logger.info(f"PAPER TRADING: Filled {order.side} {order.symbol} at {fill_price:.8f} (qty: {order.qty})")
            
        except Exception as e:
            logger.error(f"Error filling order: {e}")
            logger.error(traceback.format_exc())

    async def _broadcast_status(self, status: str, error: str = None):
        """Push detailed status update to frontend via WebSocket."""
        try:
            # Get all positions and calculate PnL
            all_positions = store.positions.get_all_positions()
            total_pnl = sum(p.pnl for p in all_positions)
            
            # Get all active orders
            all_active_orders = store.orders.get_all_active_orders()
            
            payload = {
                'type': 'live_status',
                'data': {
                    'status': status,
                    'state': self.state.value,
                    'timestamp': int(time.time() * 1000),
                    'trading_mode': 'paper' if self.paper_mode else 'real',
                    'current_time': store.app.time,
                    'positions': [
                        {
                            'symbol': p.symbol,
                            'qty': float(p.qty),
                            'entry_price': float(p.entry_price),
                            'current_price': float(p.current_price),
                            'pnl': float(p.pnl),
                            'pnl_percentage': float(p.pnl_percent) if hasattr(p, 'pnl_percent') else 0.0,
                            'type': p.type,
                        }
                        for p in all_positions
                    ],
                    'active_orders': len(all_active_orders),
                    'total_pnl': float(total_pnl),
                    'stats': {
                        'total_trades': self.stats.total_trades,
                        'winning_trades': self.stats.winning_trades,
                        'losing_trades': self.stats.losing_trades,
                        'total_fees': float(self.stats.total_fees),
                        'largest_win': float(self.stats.largest_win),
                        'largest_loss': float(self.stats.largest_loss),
                    }
                }
            }
            
            if error:
                payload['data']['error'] = error
            
            await ws_manager.broadcast(nh.json_dumps(payload))
            
        except Exception as e:
            logger.error(f"Error broadcasting status: {e}")
            logger.error(traceback.format_exc())
    
    def on_position_open(self, callback: Callable):
        """Register a callback for when a position opens."""
        self._on_position_open = callback
        return self
    
    def on_position_close(self, callback: Callable):
        """Register a callback for when a position closes."""
        self._on_position_close = callback
        return self
    
    def on_order_placed(self, callback: Callable):
        """Register a callback for when an order is placed."""
        self._on_order_placed = callback
        return self
    
    def on_order_filled(self, callback: Callable):
        """Register a callback for when an order is filled."""
        self._on_order_filled = callback
        return self
    
    def get_stats(self) -> Dict:
        """Get live trading statistics."""
        return {
            'total_trades': self.stats.total_trades,
            'winning_trades': self.stats.winning_trades,
            'losing_trades': self.stats.losing_trades,
            'win_rate': (self.stats.winning_trades / self.stats.total_trades * 100) if self.stats.total_trades > 0 else 0,
            'total_pnl': self.stats.total_pnl,
            'total_fees': self.stats.total_fees,
            'largest_win': self.stats.largest_win,
            'largest_loss': self.stats.largest_loss,
            'session_duration_ms': int(time.time() * 1000) - self.stats.start_time,
        }
    
    def get_state(self) -> Dict:
        """Get current live trading state."""
        return {
            'state': self.state.value,
            'is_running': self.is_running,
            'paper_mode': self.paper_mode,
            'error': self._error_message,
            'routes': [
                {
                    'symbol': r.symbol,
                    'timeframe': r.timeframe,
                    'exchange': r.exchange,
                }
                for r in self.routes
            ]
        }
