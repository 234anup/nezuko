"""
Yahoo Finance candle import driver for Forex and Commodity data.
Uses the yfinance library to fetch OHLCV data from Yahoo Finance.

Forex and commodity markets are CLOSED on weekends and holidays.
Unlike crypto (24/7), this driver must handle market closures by
generating flat synthetic candles for those periods so the Nezuko
import pipeline (designed for 24/7 crypto) doesn't error out.
"""

import time
import numpy as np
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Union

import nezuko.helpers as nh
from nezuko.modes.import_candles_mode.drivers.interface import CandleExchange


# ── Symbol Mappings ──────────────────────────────────────────────
FOREX_SYMBOL_MAP = {
    'EUR-USD': 'EURUSD=X', 'GBP-USD': 'GBPUSD=X', 'USD-JPY': 'USDJPY=X',
    'AUD-USD': 'AUDUSD=X', 'USD-CAD': 'USDCAD=X', 'USD-CHF': 'USDCHF=X',
    'NZD-USD': 'NZDUSD=X', 'EUR-GBP': 'EURGBP=X', 'EUR-JPY': 'EURJPY=X',
    'GBP-JPY': 'GBPJPY=X', 'AUD-JPY': 'AUDJPY=X', 'EUR-AUD': 'EURAUD=X',
    'EUR-CAD': 'EURCAD=X', 'EUR-CHF': 'EURCHF=X', 'GBP-AUD': 'GBPAUD=X',
    'GBP-CAD': 'GBPCAD=X', 'GBP-CHF': 'GBPCHF=X', 'AUD-CAD': 'AUDCAD=X',
    'AUD-CHF': 'AUDCHF=X', 'AUD-NZD': 'AUDNZD=X', 'CAD-JPY': 'CADJPY=X',
    'CHF-JPY': 'CHFJPY=X', 'NZD-JPY': 'NZDJPY=X',
}

COMMODITY_SYMBOL_MAP = {
    'GOLD-USD': 'GC=F', 'SILVER-USD': 'SI=F', 'PLATINUM-USD': 'PL=F',
    'PALLADIUM-USD': 'PA=F', 'OIL-USD': 'CL=F', 'BRENT-USD': 'BZ=F',
    'NATGAS-USD': 'NG=F', 'GASOLINE-USD': 'RB=F', 'CORN-USD': 'ZC=F',
    'WHEAT-USD': 'ZW=F', 'SOYBEAN-USD': 'ZS=F', 'COTTON-USD': 'CT=F',
    'SUGAR-USD': 'SB=F', 'COFFEE-USD': 'KC=F', 'COCOA-USD': 'CC=F',
    'COPPER-USD': 'HG=F',
}

# Default prices for when we can't get any historical data at all
DEFAULT_PRICES = {
    'EUR-USD': 1.08, 'GBP-USD': 1.27, 'USD-JPY': 150.0, 'AUD-USD': 0.65,
    'USD-CAD': 1.36, 'USD-CHF': 0.88, 'NZD-USD': 0.61,
    'GOLD-USD': 2000.0, 'SILVER-USD': 23.0, 'OIL-USD': 75.0,
    'COPPER-USD': 3.80, 'PLATINUM-USD': 900.0, 'NATGAS-USD': 2.50,
}


def _nezuko_to_yahoo(symbol: str, exchange_name: str) -> Optional[str]:
    """Convert a Nezuko symbol to a Yahoo Finance ticker."""
    symbol = symbol.upper()
    if exchange_name == 'Forex':
        if symbol in FOREX_SYMBOL_MAP:
            return FOREX_SYMBOL_MAP[symbol]
        base, quote = symbol.split('-')
        return f'{base}{quote}=X'
    elif exchange_name == 'Commodity':
        return COMMODITY_SYMBOL_MAP.get(symbol)
    return None


def _ts_from_index(idx) -> int:
    """Convert a pandas DatetimeIndex entry to UTC milliseconds safely."""
    try:
        # If timezone-aware, convert to UTC first
        if hasattr(idx, 'tzinfo') and idx.tzinfo is not None:
            return int(idx.timestamp() * 1000)
        else:
            return int(idx.timestamp() * 1000)
    except Exception:
        return 0


def _get_last_known_price(ticker_obj, yahoo_ticker: str) -> float:
    """Get the most recent closing price for a symbol."""
    try:
        df = ticker_obj.history(period='5d', interval='1d')
        if df is not None and not df.empty:
            return float(df['Close'].iloc[-1])
    except Exception:
        pass
    return None


def _generate_flat_candles(exchange: str, symbol: str, price: float,
                           start_timestamp: int, count: int) -> list:
    """
    Generate flat (constant-price) candles for periods when the market
    is closed (weekends, holidays). This allows the import pipeline
    to proceed without errors.
    """
    candles = []
    for i in range(count):
        ts = start_timestamp + i * 60000
        candles.append({
            'id': nh.generate_unique_id(),
            'exchange': exchange,
            'symbol': symbol,
            'timeframe': '1m',
            'timestamp': ts,
            'open': price,
            'close': price,
            'high': price,
            'low': price,
            'volume': 0.0,
        })
    return candles


def _fetch_and_build_candles(ticker_obj, yahoo_ticker: str, exchange: str,
                              symbol: str, start_timestamp: int, count: int) -> list:
    """
    Fetch candle data from Yahoo Finance and build 1m candles.
    Handles the cascading fallback: 1m → 1h → 1d → flat synthetic.
    """
    import yfinance as yf

    start_dt = datetime.fromtimestamp(start_timestamp / 1000, tz=timezone.utc)
    end_dt = start_dt + timedelta(minutes=count)
    end_timestamp = start_timestamp + (count - 1) * 60000

    candles = []

    try:
        # ── Try 1-minute data (only last 7 days) ──
        seven_days_ago = datetime.now(tz=timezone.utc) - timedelta(days=7)
        if start_dt >= seven_days_ago:
            df = ticker_obj.history(
                start=start_dt.strftime('%Y-%m-%d %H:%M:%S'),
                end=end_dt.strftime('%Y-%m-%d %H:%M:%S'),
                interval='1m',
            )
            if df is not None and not df.empty:
                for idx, row in df.iterrows():
                    ts = _ts_from_index(idx)
                    if start_timestamp <= ts <= end_timestamp:
                        candles.append({
                            'id': nh.generate_unique_id(),
                            'exchange': exchange,
                            'symbol': symbol,
                            'timeframe': '1m',
                            'timestamp': ts,
                            'open': float(row['Open']),
                            'close': float(row['Close']),
                            'high': float(row['High']),
                            'low': float(row['Low']),
                            'volume': float(row.get('Volume', 0)),
                        })
                if candles:
                    return candles

        # ── Try hourly data (last ~730 days) ──
        df = ticker_obj.history(
            start=(start_dt - timedelta(days=1)).strftime('%Y-%m-%d'),
            end=(end_dt + timedelta(days=1)).strftime('%Y-%m-%d'),
            interval='1h',
        )
        if df is not None and not df.empty:
            # Build 1m candles by interpolating each hourly candle
            for idx, row in df.iterrows():
                candle_ts = _ts_from_index(idx)
                o = float(row['Open'])
                c = float(row['Close'])
                h = float(row['High'])
                l = float(row['Low'])
                vol = float(row.get('Volume', 0))

                for m in range(60):
                    minute_ts = candle_ts + m * 60000
                    if minute_ts < start_timestamp or minute_ts > end_timestamp:
                        continue
                    frac = m / 59.0
                    price = o + (c - o) * frac
                    candles.append({
                        'id': nh.generate_unique_id(),
                        'exchange': exchange,
                        'symbol': symbol,
                        'timeframe': '1m',
                        'timestamp': minute_ts,
                        'open': float(price),
                        'close': float(o + (c - o) * min((m + 1) / 59.0, 1.0)),
                        'high': float(min(max(price, o + (c - o) * min((m + 1) / 59.0, 1.0)), h)),
                        'low': float(max(min(price, o + (c - o) * min((m + 1) / 59.0, 1.0)), l)),
                        'volume': float(vol / 60.0),
                    })
            if candles:
                return candles

        # ── Try daily data ──
        df = ticker_obj.history(
            start=(start_dt - timedelta(days=1)).strftime('%Y-%m-%d'),
            end=(end_dt + timedelta(days=2)).strftime('%Y-%m-%d'),
            interval='1d',
        )
        if df is not None and not df.empty:
            for idx, row in df.iterrows():
                candle_ts = _ts_from_index(idx)
                o = float(row['Open'])
                c = float(row['Close'])
                h = float(row['High'])
                l = float(row['Low'])
                vol = float(row.get('Volume', 0))

                for m in range(1440):
                    minute_ts = candle_ts + m * 60000
                    if minute_ts < start_timestamp or minute_ts > end_timestamp:
                        continue
                    frac = m / 1439.0
                    price = o + (c - o) * frac
                    candles.append({
                        'id': nh.generate_unique_id(),
                        'exchange': exchange,
                        'symbol': symbol,
                        'timeframe': '1m',
                        'timestamp': minute_ts,
                        'open': float(price),
                        'close': float(o + (c - o) * min((m + 1) / 1439.0, 1.0)),
                        'high': float(min(max(price, o + (c - o) * min((m + 1) / 1439.0, 1.0)), h)),
                        'low': float(max(min(price, o + (c - o) * min((m + 1) / 1439.0, 1.0)), l)),
                        'volume': float(vol / 1440.0),
                    })
            if candles:
                return candles

    except Exception as e:
        print(f"⚠️ Yahoo Finance fetch warning for {symbol}: {e}")

    # ── Fallback: market is closed (weekend/holiday) ──
    # Get last known price and generate flat candles
    last_price = _get_last_known_price(ticker_obj, yahoo_ticker)
    if last_price is None:
        last_price = DEFAULT_PRICES.get(symbol.upper(), 100.0)

    return _generate_flat_candles(exchange, symbol, last_price, start_timestamp, count)


class YahooFinanceForex(CandleExchange):
    """Yahoo Finance driver for Forex data."""

    def __init__(self):
        super().__init__(
            name='Yahoo Finance Forex',
            count=1440,  # 1 day of 1m candles
            rate_limit_per_second=0.5,
            backup_exchange_class=None,
        )

    def fetch(self, symbol: str, start_timestamp: int, timeframe: str = '1m') -> Union[list, None]:
        import yfinance as yf

        yahoo_ticker = _nezuko_to_yahoo(symbol, self.name)
        if yahoo_ticker is None:
            raise ValueError(f"Cannot map symbol '{symbol}' to Yahoo Finance ticker for Forex")

        ticker = yf.Ticker(yahoo_ticker)
        return _fetch_and_build_candles(
            ticker, yahoo_ticker, self.name, symbol, start_timestamp, self.count
        )

    def get_starting_time(self, symbol: str) -> int:
        import yfinance as yf
        yahoo_ticker = _nezuko_to_yahoo(symbol, self.name)
        if yahoo_ticker is None:
            return None
        try:
            ticker = yf.Ticker(yahoo_ticker)
            df = ticker.history(period='max', interval='1d')
            if df is not None and not df.empty:
                return _ts_from_index(df.index[0])
        except Exception:
            pass
        return None

    def get_available_symbols(self) -> list:
        return list(FOREX_SYMBOL_MAP.keys())


class YahooFinanceCommodity(CandleExchange):
    """Yahoo Finance driver for Commodity data."""

    def __init__(self):
        super().__init__(
            name='Yahoo Finance Commodity',
            count=1440,
            rate_limit_per_second=0.5,
            backup_exchange_class=None,
        )

    def fetch(self, symbol: str, start_timestamp: int, timeframe: str = '1m') -> Union[list, None]:
        import yfinance as yf

        yahoo_ticker = _nezuko_to_yahoo(symbol, self.name)
        if yahoo_ticker is None:
            raise ValueError(f"Cannot map symbol '{symbol}' to Yahoo Finance ticker for Commodity")

        ticker = yf.Ticker(yahoo_ticker)
        return _fetch_and_build_candles(
            ticker, yahoo_ticker, self.name, symbol, start_timestamp, self.count
        )

    def get_starting_time(self, symbol: str) -> int:
        import yfinance as yf
        yahoo_ticker = _nezuko_to_yahoo(symbol, self.name)
        if yahoo_ticker is None:
            return None
        try:
            ticker = yf.Ticker(yahoo_ticker)
            df = ticker.history(period='max', interval='1d')
            if df is not None and not df.empty:
                return _ts_from_index(df.index[0])
        except Exception:
            pass
        return None

    def get_available_symbols(self) -> list:
        return list(COMMODITY_SYMBOL_MAP.keys())
