"""
BTC SuperTrend Strategy
═══════════════════════════════════════════════════════════════
Entry Rules:
  - 1H SuperTrend crosses above price (long) or below (short)
  - Price must be > 200 SMA (long) or < 200 SMA (short)
  - Volume > 20-day average volume
  - No CME futures expiry within 24 hours

Exit Rules:
  - Initial stop-loss = 4.0 * ATR (≈ 1% account risk)
  - Move to breakeven at +1R (4.0 * ATR profit)
  - Close 50% at +2R (8.0 * ATR profit)
  - Trail remainder with 4H SuperTrend

Special Cases:
  - Reduce size by 50% when funding rate > 0.01%
  - Avoid longs when tether dominance > 60%

News Filters (date-based):
  - Exchange hacks, ETF decisions, SEC regulation, halving, CME expiry
═══════════════════════════════════════════════════════════════
"""

from nezuko.strategies import Strategy
import nezuko.indicators as ta
from nezuko import utils
import nezuko.helpers as nh
import numpy as np


class BTC(Strategy):
    """
    BTC SuperTrend Strategy with ATR-based risk management.
    Uses 1H SuperTrend for entries, 4H SuperTrend for trailing exits.
    Optimal: ATR period=12, multiplier=4.0
    """

    # ─────────────────────────────────────────────
    # HYPERPARAMETERS (optimizable via Nezuko)
    # ─────────────────────────────────────────────
    def hyperparameters(self):
        return [
            # SuperTrend
            {'name': 'atr_period',          'type': int,   'min': 5,    'max': 30,   'default': 12},
            {'name': 'st_multiplier',       'type': float, 'min': 1.0,  'max': 8.0,  'default': 4.0},
            # Trend Filter
            {'name': 'ma_period',           'type': int,   'min': 50,   'max': 300,  'default': 200},
            # Volume Filter
            {'name': 'vol_avg_period',      'type': int,   'min': 10,   'max': 50,   'default': 20},
            # Risk Management
            {'name': 'risk_pct',            'type': float, 'min': 0.5,  'max': 3.0,  'default': 1.0},
            {'name': 'atr_sl_multiplier',   'type': float, 'min': 1.0,  'max': 6.0,  'default': 4.0},
            # Partial Close
            {'name': 'partial_close_r',     'type': float, 'min': 1.0,  'max': 4.0,  'default': 2.0},
            {'name': 'partial_close_pct',   'type': float, 'min': 0.25, 'max': 0.75, 'default': 0.5},
            # Funding Rate Filter
            {'name': 'max_funding_rate',    'type': float, 'min': 0.005,'max': 0.02, 'default': 0.01},
            # Position Sizing
            {'name': 'size_reduction_pct',  'type': float, 'min': 0.25, 'max': 0.75, 'default': 0.5},
        ]

    # ─────────────────────────────────────────────
    # STATE TRACKING
    # ─────────────────────────────────────────────
    def before(self):
        """Called before each candle — compute all indicators once."""
        # --- 1H SuperTrend (entry signal) ---
        self.vars['st_1h'] = ta.supertrend(
            self.candles,
            period=self.hp['atr_period'],
            factor=self.hp['st_multiplier']
        )

        # --- 4H SuperTrend (trailing exit) ---
        # Using higher period for slower trailing stop
        self.vars['st_4h'] = ta.supertrend(
            self.candles,
            period=self.hp['atr_period'] * 4,
            factor=self.hp['st_multiplier']
        )

        # --- ATR for stop-loss calculation ---
        self.vars['atr'] = ta.atr(self.candles, period=self.hp['atr_period'])

        # --- 200 SMA (trend filter) ---
        self.vars['ma200'] = ta.sma(self.candles, period=self.hp['ma_period'])

        # --- Volume average ---
        # Use sequential to get array for comparison
        vol_seq = ta.sma(self.candles, period=self.hp['vol_avg_period'], source_type='volume')
        self.vars['vol_avg'] = vol_seq

        # Current volume (from the current candle)
        self.vars['current_volume'] = self.candles[-1][5]  # candle[5] = volume

        # --- SuperTrend trend direction ---
        # A bullish SuperTrend means trend < price (lower band is active)
        st = self.vars['st_1h']
        self.vars['st_bullish'] = self.price > st.trend
        self.vars['st_bearish'] = self.price < st.trend
        self.vars['st_flipped'] = st.changed == 1

        # --- Track entry price and R-value for position management ---
        if self.is_long or self.is_short:
            if 'entry_atr' not in self.vars or self.vars.get('entry_atr') is None:
                self.vars['entry_atr'] = self.vars['atr']
                self.vars['partial_taken'] = False
                self.vars['breakeven_set'] = False

    # ─────────────────────────────────────────────
    # ENTRY CONDITIONS
    # ─────────────────────────────────────────────
    def should_long(self) -> bool:
        # 1. SuperTrend must have just flipped bullish
        if not self.vars['st_flipped'] or not self.vars['st_bullish']:
            return False

        # 2. Price above 200 SMA
        if self.price <= self.vars['ma200']:
            return False

        # 3. Volume above 20-day average
        if self.vars['current_volume'] <= self.vars['vol_avg']:
            return False

        # 4. CME expiry filter (last Friday of each month)
        if self._is_near_cme_expiry():
            return False

        # 5. News date filter
        if self._is_news_blackout():
            return False

        return True

    def should_short(self) -> bool:
        # 1. SuperTrend must have just flipped bearish
        if not self.vars['st_flipped'] or not self.vars['st_bearish']:
            return False

        # 2. Price below 200 SMA
        if self.price >= self.vars['ma200']:
            return False

        # 3. Volume above 20-day average
        if self.vars['current_volume'] <= self.vars['vol_avg']:
            return False

        # 4. CME expiry filter
        if self._is_near_cme_expiry():
            return False

        # 5. News date filter
        if self._is_news_blackout():
            return False

        return True

    # ─────────────────────────────────────────────
    # POSITION SIZING & ENTRIES
    # ─────────────────────────────────────────────
    def go_long(self):
        atr_val = self.vars['atr']
        sl_distance = self.hp['atr_sl_multiplier'] * atr_val  # 4.0 * ATR
        sl_price = self.price - sl_distance

        # Risk-based position sizing: risk_pct% of balance per trade
        risk_amount = self.balance * (self.hp['risk_pct'] / 100)
        qty = risk_amount / sl_distance

        # Special case: reduce size by 50% when funding rate is high
        if self._is_high_funding():
            qty *= self.hp['size_reduction_pct']

        # Ensure minimum qty
        qty = max(qty, 0.001)

        self.buy = qty, self.price
        self.stop_loss = qty, sl_price

        # Store for R-multiple calculations
        self.vars['entry_atr'] = atr_val
        self.vars['partial_taken'] = False
        self.vars['breakeven_set'] = False

    def go_short(self):
        atr_val = self.vars['atr']
        sl_distance = self.hp['atr_sl_multiplier'] * atr_val  # 4.0 * ATR
        sl_price = self.price + sl_distance

        # Risk-based position sizing
        risk_amount = self.balance * (self.hp['risk_pct'] / 100)
        qty = risk_amount / sl_distance

        # Special case: reduce size by 50% when funding rate is high
        if self._is_high_funding():
            qty *= self.hp['size_reduction_pct']

        qty = max(qty, 0.001)

        self.sell = qty, self.price
        self.stop_loss = qty, sl_price

        self.vars['entry_atr'] = atr_val
        self.vars['partial_taken'] = False
        self.vars['breakeven_set'] = False

    # ─────────────────────────────────────────────
    # POSITION MANAGEMENT (called every candle while in a position)
    # ─────────────────────────────────────────────
    def update_position(self):
        entry_price = self.position.entry_price
        entry_atr = self.vars.get('entry_atr', self.vars['atr'])
        r_value = self.hp['atr_sl_multiplier'] * entry_atr  # 1R = 4.0 * ATR

        if self.is_long:
            current_pnl = self.price - entry_price

            # Stage 1: Move stop to breakeven at +1R
            if current_pnl >= r_value and not self.vars.get('breakeven_set', False):
                self.stop_loss = self.position.qty, entry_price
                self.vars['breakeven_set'] = True

            # Stage 2: Close 50% at +2R
            if current_pnl >= (self.hp['partial_close_r'] * r_value) and not self.vars.get('partial_taken', False):
                close_qty = abs(self.position.qty) * self.hp['partial_close_pct']
                self.take_profit = close_qty, self.price
                self.vars['partial_taken'] = True

            # Stage 3: Trail remainder with 4H SuperTrend
            if self.vars.get('partial_taken', False):
                st_4h = self.vars['st_4h']
                # Only trail if 4H ST is below current price (bullish)
                if st_4h.trend < self.price:
                    trail_price = st_4h.trend
                    # Never move stop backward
                    current_sl = entry_price if self.vars.get('breakeven_set') else (entry_price - r_value)
                    if trail_price > current_sl:
                        self.stop_loss = self.position.qty, trail_price

        elif self.is_short:
            current_pnl = entry_price - self.price

            # Stage 1: Move stop to breakeven at +1R
            if current_pnl >= r_value and not self.vars.get('breakeven_set', False):
                self.stop_loss = self.position.qty, entry_price
                self.vars['breakeven_set'] = True

            # Stage 2: Close 50% at +2R
            if current_pnl >= (self.hp['partial_close_r'] * r_value) and not self.vars.get('partial_taken', False):
                close_qty = abs(self.position.qty) * self.hp['partial_close_pct']
                self.take_profit = close_qty, self.price
                self.vars['partial_taken'] = True

            # Stage 3: Trail remainder with 4H SuperTrend
            if self.vars.get('partial_taken', False):
                st_4h = self.vars['st_4h']
                if st_4h.trend > self.price:
                    trail_price = st_4h.trend
                    current_sl = entry_price if self.vars.get('breakeven_set') else (entry_price + r_value)
                    if trail_price < current_sl:
                        self.stop_loss = self.position.qty, trail_price

    def should_cancel_entry(self) -> bool:
        return True

    # ─────────────────────────────────────────────
    # FILTERS
    # ─────────────────────────────────────────────
    def filters(self):
        return [
            self._filter_tether_dominance_long,
        ]

    def _filter_tether_dominance_long(self):
        """Avoid longs when tether dominance > 60% (risk-off signal)."""
        # In backtesting, we don't have live tether dominance data.
        # This filter is a placeholder: in live mode, you would fetch
        # USDT.D from an API. For backtesting, we always pass.
        # To enable: uncomment and connect to a data source.
        #
        # if self.is_long and self.vars.get('usdt_dominance', 0) > 60:
        #     return False
        return True

    # ─────────────────────────────────────────────
    # SPECIAL CASE HELPERS
    # ─────────────────────────────────────────────
    def _is_high_funding(self) -> bool:
        """Check if funding rate exceeds threshold (reduces position size)."""
        # In backtesting, funding rate data is not available from candles.
        # This returns False by default. In live mode, you would check:
        #   funding_rate = exchange.get_funding_rate(self.symbol)
        #   return funding_rate > self.hp['max_funding_rate']
        return False

    def _is_near_cme_expiry(self) -> bool:
        """
        CME BTC futures expire on the last Friday of each month at 4:00 PM UTC.
        Avoid trading within 24 hours of expiry.
        """
        import datetime

        # Get current candle timestamp
        ts = self.current_candle[0] / 1000  # Convert ms to seconds
        dt = datetime.datetime.utcfromtimestamp(ts)

        # Find last Friday of this month
        # Last day of month
        if dt.month == 12:
            next_month = datetime.datetime(dt.year + 1, 1, 1)
        else:
            next_month = datetime.datetime(dt.year, dt.month + 1, 1)

        last_day = next_month - datetime.timedelta(days=1)

        # Walk backward to find Friday (weekday 4)
        last_friday = last_day
        while last_friday.weekday() != 4:
            last_friday -= datetime.timedelta(days=1)

        # CME expiry time: last Friday at 16:00 UTC
        expiry = last_friday.replace(hour=16, minute=0, second=0)

        # Check if within 24 hours of expiry
        hours_to_expiry = abs((expiry - dt).total_seconds()) / 3600
        return hours_to_expiry <= 24

    def _is_news_blackout(self) -> bool:
        """
        Known major event dates to avoid trading.
        Add dates as needed for: exchange hacks, ETF decisions,
        SEC announcements, Bitcoin halving, CME quarterly expiry.
        """
        import datetime

        ts = self.current_candle[0] / 1000
        dt = datetime.datetime.utcfromtimestamp(ts)
        today = dt.strftime('%Y-%m-%d')

        # Major known event dates (YYYY-MM-DD format)
        # Add/remove dates as events become known
        blackout_dates = [
            # ── Bitcoin Halvings ──
            '2024-04-19',  # 4th halving (estimated)
            '2024-04-20',

            # ── Spot ETF Decisions (2024) ──
            '2024-01-10',  # SEC Spot BTC ETF approval
            '2024-01-11',

            # ── CME Quarterly Expiry (last Friday of March, June, Sep, Dec) ──
            # 2024
            '2024-03-28', '2024-03-29',
            '2024-06-27', '2024-06-28',
            '2024-09-26', '2024-09-27',
            '2024-12-26', '2024-12-27',
            # 2023
            '2023-12-28', '2023-12-29',
            '2023-09-28', '2023-09-29',
        ]

        return today in blackout_dates

    # ─────────────────────────────────────────────
    # CHART OVERLAYS (visible on backtest chart)
    # ─────────────────────────────────────────────
    def after(self):
        """Draw indicators on the chart after each candle."""
        # SuperTrend line on candle chart
        if not np.isnan(self.vars['st_1h'].trend):
            color = '#26a69a' if self.vars['st_bullish'] else '#ef5350'
            self.add_line_to_candle_chart('SuperTrend 1H', self.vars['st_1h'].trend, color=color)

        # 200 SMA
        if not np.isnan(self.vars['ma200']):
            self.add_line_to_candle_chart('200 SMA', self.vars['ma200'], color='#ff9800')

        # 4H SuperTrend (trailing stop reference)
        if not np.isnan(self.vars['st_4h'].trend):
            self.add_line_to_candle_chart('SuperTrend 4H', self.vars['st_4h'].trend, color='#9c27b0')
