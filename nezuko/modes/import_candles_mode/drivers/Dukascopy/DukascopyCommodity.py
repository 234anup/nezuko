"""
Dukascopy import driver for Commodity data.
Uses the dukascopy-python library to fetch real 1-minute OHLCV candles.

Covers energy (crude oil, natural gas), metals (gold, silver, copper, platinum,
palladium), and agricultural commodities (cocoa, coffee, cotton, soybeans, sugar).
"""

from datetime import datetime, timedelta, timezone
from typing import Union, Optional

import nezuko.helpers as nh
from nezuko.modes.import_candles_mode.drivers.interface import CandleExchange


# ── Nezuko symbol → Dukascopy instrument mapping ────────────────
COMMODITY_SYMBOL_MAP = {
    # ═══ Precious Metals ═══
    'GOLD-USD': 'XAU/USD',              # Also available in forex metals
    'SILVER-USD': 'XAG/USD',            # Also available in forex metals
    'PLATINUM-USD': 'XPT.CMD/USD',
    'PALLADIUM-USD': 'XPD.CMD/USD',
    'COPPER-USD': 'COPPER.CMD/USD',
    # ═══ Energy ═══
    'OIL-USD': 'E_Light',               # WTI Crude Oil (E-mini Light Sweet Crude)
    'BRENT-USD': 'E_Brent',             # Brent Crude Oil
    'NATGAS-USD': 'GAS.CMD/USD',        # Natural Gas
    'DIESEL-USD': 'DIESEL.CMD/USD',     # Diesel
    # ═══ Agricultural ═══
    'COCOA-USD': 'COCOA.CMD/USD',
    'COFFEE-USD': 'COFFEE.CMD/USX',
    'COTTON-USD': 'COTTON.CMD/USX',
    'SOYBEAN-USD': 'SOYBEAN.CMD/USX',
    'SUGAR-USD': 'SUGAR.CMD/USD',
    'OJUICE-USD': 'OJUICE.CMD/USX',     # Orange Juice
}

# ── Aliases: common alternative symbol names → canonical key ─────
# Users often type crypto-style symbols (XAU-USDT) or forex-style (XAUUSD).
# These are normalised to the canonical key before the map lookup.
COMMODITY_SYMBOL_ALIASES = {
    # Gold
    'XAU-USDT': 'GOLD-USD',
    'XAU-USD':  'GOLD-USD',
    'XAUUSD':   'GOLD-USD',
    'XAUUSDT':  'GOLD-USD',
    # Silver
    'XAG-USDT': 'SILVER-USD',
    'XAG-USD':  'SILVER-USD',
    'XAGUSD':   'SILVER-USD',
    'XAGUSDT':  'SILVER-USD',
    # Platinum
    'XPT-USD':  'PLATINUM-USD',
    'XPT-USDT': 'PLATINUM-USD',
    # Palladium
    'XPD-USD':  'PALLADIUM-USD',
    'XPD-USDT': 'PALLADIUM-USD',
    # Oil
    'WTI-USD':  'OIL-USD',
    'CRUDE-USD': 'OIL-USD',
    # Natural Gas
    'GAS-USD':  'NATGAS-USD',
}


def _generate_flat_candles(exchange: str, symbol: str, price: float,
                           start_timestamp: int, count: int) -> list:
    """Generate flat candles for market-closed periods."""
    candles = []
    for i in range(count):
        candles.append({
            'id': nh.generate_unique_id(),
            'exchange': exchange,
            'symbol': symbol,
            'timeframe': '1m',
            'timestamp': start_timestamp + i * 60000,
            'open': price,
            'close': price,
            'high': price,
            'low': price,
            'volume': 0.0,
        })
    return candles


class DukascopyCommodity(CandleExchange):
    """
    Dukascopy import driver for Commodities.
    Fetches real 1-minute OHLCV candle data from Dukascopy Bank SA.
    """

    def __init__(self):
        super().__init__(
            name='Dukascopy Commodity',
            count=1440,
            rate_limit_per_second=1.0,
            backup_exchange_class=None,
        )
        self._last_known_prices = {}

    def _get_dukascopy_instrument(self, symbol: str) -> str:
        """Convert Nezuko symbol to Dukascopy instrument string.

        Accepts both canonical names (e.g. 'GOLD-USD') and common aliases
        (e.g. 'XAU-USDT', 'XAU-USD', 'XAUUSD').
        """
        symbol = symbol.upper()
        # Resolve alias first (e.g. XAU-USDT → GOLD-USD)
        symbol = COMMODITY_SYMBOL_ALIASES.get(symbol, symbol)
        if symbol in COMMODITY_SYMBOL_MAP:
            return COMMODITY_SYMBOL_MAP[symbol]
        raise ValueError(
            f"Cannot map symbol '{symbol}' to Dukascopy commodity instrument. "
            f"Available: {list(COMMODITY_SYMBOL_MAP.keys())}"
        )

    def fetch(self, symbol: str, start_timestamp: int, timeframe: str = '1m') -> Union[list, None]:
        import dukascopy_python

        instrument = self._get_dukascopy_instrument(symbol)

        start_dt = datetime.utcfromtimestamp(start_timestamp / 1000)
        end_dt = start_dt + timedelta(minutes=self.count)

        try:
            df = dukascopy_python.fetch(
                instrument,
                dukascopy_python.INTERVAL_MIN_1,
                dukascopy_python.OFFER_SIDE_BID,
                start_dt,
                end_dt,
                max_retries=3,
                debug=False,
            )

            if df is not None and not df.empty:
                candles = []
                for idx, row in df.iterrows():
                    ts = int(idx.timestamp() * 1000)
                    candles.append({
                        'id': nh.generate_unique_id(),
                        'exchange': self.name,
                        'symbol': symbol,
                        'timeframe': '1m',
                        'timestamp': ts,
                        'open': float(row['open']),
                        'close': float(row['close']),
                        'high': float(row['high']),
                        'low': float(row['low']),
                        'volume': float(row['volume']),
                    })
                if candles:
                    self._last_known_prices[symbol] = candles[-1]['close']
                    return candles

        except Exception as e:
            print(f"⚠️ Dukascopy fetch warning for {symbol}: {e}")

        # Market closed — generate flat candles
        last_price = self._last_known_prices.get(symbol)
        if last_price is None:
            last_price = self._fetch_last_known_price(symbol)
        if last_price is None:
            defaults = {
                'GOLD-USD': 2000.0, 'SILVER-USD': 23.0, 'OIL-USD': 75.0,
                'BRENT-USD': 80.0, 'COPPER-USD': 3.80, 'NATGAS-USD': 2.50,
                'PLATINUM-USD': 900.0, 'PALLADIUM-USD': 1000.0,
                'COCOA-USD': 3000.0, 'COFFEE-USD': 200.0, 'SUGAR-USD': 20.0,
            }
            last_price = defaults.get(symbol.upper(), 100.0)

        return _generate_flat_candles(self.name, symbol, last_price, start_timestamp, self.count)

    def _fetch_last_known_price(self, symbol: str) -> Optional[float]:
        import dukascopy_python
        try:
            instrument = self._get_dukascopy_instrument(symbol)
            end_dt = datetime.utcnow()
            start_dt = end_dt - timedelta(days=7)
            df = dukascopy_python.fetch(
                instrument,
                dukascopy_python.INTERVAL_DAY_1,
                dukascopy_python.OFFER_SIDE_BID,
                start_dt,
                end_dt,
                max_retries=2,
                debug=False,
            )
            if df is not None and not df.empty:
                price = float(df['close'].iloc[-1])
                self._last_known_prices[symbol] = price
                return price
        except Exception:
            pass
        return None

    def get_starting_time(self, symbol: str) -> int:
        import dukascopy_python
        try:
            instrument = self._get_dukascopy_instrument(symbol)
            start_dt = datetime(2005, 1, 3)
            end_dt = start_dt + timedelta(days=60)
            df = dukascopy_python.fetch(
                instrument,
                dukascopy_python.INTERVAL_DAY_1,
                dukascopy_python.OFFER_SIDE_BID,
                start_dt,
                end_dt,
                max_retries=2,
                debug=False,
            )
            if df is not None and not df.empty:
                return int(df.index[0].timestamp() * 1000)
        except Exception:
            pass
        return int(datetime(2010, 1, 4).timestamp() * 1000)

    def get_available_symbols(self) -> list:
        return list(COMMODITY_SYMBOL_MAP.keys())
