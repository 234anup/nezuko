"""
Gold Trading Strategy (XAUUSD)
═══════════════════════════════════════════════════════════════
Optimal Parameters:
  - ATR Period: 14
  - Multiplier: 2.8
  - Base Sessions: London (08:00 - 17:00) + NY (13:00 - 22:00)

Entry Rules:
  - 1H SuperTrend Signal
  - Real yields < -1% (long) or > 1% (short)
  - Avoid COMEX Contract rolls
  - DXY trending opposite direction

Exit Rules:
  - Initial SL: 2.8 x ATR
  - Move SL to entry at +1R
  - Close 50% at +2R
  - Final exit on fed speech or 4H reversal

Critical Filters:
  - FOMC, Non-Farm Payrolls, CPI Release, COMEX First Notice.
═══════════════════════════════════════════════════════════════
"""

from nezuko.strategies import Strategy
import nezuko.indicators as ta
from nezuko import utils
import nezuko.helpers as nh
import numpy as np


class Gold(Strategy):
    """
    Gold (XAUUSD) Strategy
    Uses 1H SuperTrend for entries, 4H SuperTrend for trailing exits / reversals.
    Optimal: ATR period=14, multiplier=2.8
    """

    # ─────────────────────────────────────────────
    # HYPERPARAMETERS (optimizable via Nezuko)
    # ─────────────────────────────────────────────
    def hyperparameters(self):
        return [
            # SuperTrend
            {'name': 'atr_period',          'type': int,   'min': 5,    'max': 30,   'default': 14},
            {'name': 'st_multiplier',       'type': float, 'min': 1.0,  'max': 8.0,  'default': 2.8},
            # Risk Management
            {'name': 'risk_pct',            'type': float, 'min': 0.5,  'max': 3.0,  'default': 1.0},
            {'name': 'atr_sl_multiplier',   'type': float, 'min': 1.0,  'max': 6.0,  'default': 2.8},
            # Partial Close
            {'name': 'partial_close_r',     'type': float, 'min': 1.0,  'max': 4.0,  'default': 2.0},
            {'name': 'partial_close_pct',   'type': float, 'min': 0.25, 'max': 0.75, 'default': 0.5},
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

        # --- 4H SuperTrend (final exit / reversal) ---
        # Using 4x period to approximate a 4H SuperTrend on a 1H timeframe
        self.vars['st_4h'] = ta.supertrend(
            self.candles,
            period=self.hp['atr_period'] * 4,
            factor=self.hp['st_multiplier']
        )

        # --- ATR for stop-loss calculation ---
        self.vars['atr'] = ta.atr(self.candles, period=self.hp['atr_period'])

        # --- SuperTrend trend direction ---
        st = self.vars['st_1h']
        self.vars['st_bullish'] = self.price > st.trend
        self.vars['st_bearish'] = self.price < st.trend
        self.vars['st_flipped'] = st.changed == 1

        # Track entry metadata
        if self.is_long or self.is_short:
            if 'entry_atr' not in self.vars or self.vars.get('entry_atr') is None:
                self.vars['entry_atr'] = self.vars['atr']
                self.vars['partial_taken'] = False
                self.vars['breakeven_set'] = False

    # ─────────────────────────────────────────────
    # ENTRY CONDITIONS
    # ─────────────────────────────────────────────
    def should_long(self) -> bool:
        # 1. Base Session Filter 
        if not self._is_base_session():
            return False

        # 2. SuperTrend must have just flipped bullish
        if not self.vars['st_flipped'] or not self.vars['st_bullish']:
            return False

        # 3. Critical Filters
        if self._is_news_blackout() or self._is_comex_notice_or_roll():
            return False
            
        # 4. Filter: Real yields < -1%
        if not self._filter_real_yields_long():
            return False
            
        # 5. Filter: DXY trending opposite
        if not self._filter_dxy_opposite_long():
            return False

        return True

    def should_short(self) -> bool:
        # 1. Base Session Filter
        if not self._is_base_session():
            return False

        # 2. SuperTrend must have just flipped bearish
        if not self.vars['st_flipped'] or not self.vars['st_bearish']:
            return False

        # 3. Critical Filters
        if self._is_news_blackout() or self._is_comex_notice_or_roll():
            return False
            
        # 4. Filter: Real yields > 1%
        if not self._filter_real_yields_short():
            return False

        # 5. Filter: DXY trending opposite
        if not self._filter_dxy_opposite_short():
            return False

        return True

    # ─────────────────────────────────────────────
    # POSITION SIZING & ENTRIES
    # ─────────────────────────────────────────────
    def go_long(self):
        atr_val = self.vars['atr']
        sl_distance = self.hp['atr_sl_multiplier'] * atr_val  # 2.8 * ATR
        sl_price = self.price - sl_distance

        risk_amount = self.balance * (self.hp['risk_pct'] / 100)
        qty = risk_amount / sl_distance
        qty = max(qty, 0.001)

        self.buy = qty, self.price
        self.stop_loss = qty, sl_price

        self.vars['entry_atr'] = atr_val
        self.vars['partial_taken'] = False
        self.vars['breakeven_set'] = False

    def go_short(self):
        atr_val = self.vars['atr']
        sl_distance = self.hp['atr_sl_multiplier'] * atr_val  # 2.8 * ATR
        sl_price = self.price + sl_distance

        risk_amount = self.balance * (self.hp['risk_pct'] / 100)
        qty = risk_amount / sl_distance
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
        r_value = self.hp['atr_sl_multiplier'] * entry_atr  # 1R = 2.8 * ATR
        
        # Check Final Exit: 4H Reversal (Trailing / Reversal exit)
        st_4h = self.vars['st_4h']
        if self.is_long and st_4h.changed == 1 and self.price < st_4h.trend:
             self.liquidate()
             return
        elif self.is_short and st_4h.changed == 1 and self.price > st_4h.trend:
             self.liquidate()
             return

        if self.is_long:
            current_pnl = self.price - entry_price

            # Stage 1: Move SL to entry at +1R
            if current_pnl >= r_value and not self.vars.get('breakeven_set', False):
                self.stop_loss = self.position.qty, entry_price
                self.vars['breakeven_set'] = True

            # Stage 2: Close 50% at +2R
            if current_pnl >= (self.hp['partial_close_r'] * r_value) and not self.vars.get('partial_taken', False):
                close_qty = abs(self.position.qty) * self.hp['partial_close_pct']
                self.take_profit = close_qty, self.price
                self.vars['partial_taken'] = True

        elif self.is_short:
            current_pnl = entry_price - self.price

            # Stage 1: Move SL to entry at +1R
            if current_pnl >= r_value and not self.vars.get('breakeven_set', False):
                self.stop_loss = self.position.qty, entry_price
                self.vars['breakeven_set'] = True

            # Stage 2: Close 50% at +2R
            if current_pnl >= (self.hp['partial_close_r'] * r_value) and not self.vars.get('partial_taken', False):
                close_qty = abs(self.position.qty) * self.hp['partial_close_pct']
                self.take_profit = close_qty, self.price
                self.vars['partial_taken'] = True

    def should_cancel_entry(self) -> bool:
        return True

    # ─────────────────────────────────────────────
    # FILTERS & SPECIAL CONDITIONS
    # ─────────────────────────────────────────────
    def _is_base_session(self) -> bool:
        """
        Base Sessions: London (08:00 - 17:00) + NY (13:00 - 22:00) UTC
        """
        import datetime
        ts = self.current_candle[0] / 1000
        dt = datetime.datetime.utcfromtimestamp(ts)
        hour = dt.hour
        
        # Combined range 08:00 - 22:00 covers both sessions
        return 8 <= hour < 22

    def _filter_real_yields_long(self) -> bool:
        """
        Real yields < -1% (long). 
        Backtesting placeholder: returns True by default.
        """
        return True
        
    def _filter_real_yields_short(self) -> bool:
        """
        Real yields > 1% (short). 
        Backtesting placeholder: returns True by default.
        """
        return True

    def _filter_dxy_opposite_long(self) -> bool:
        """
        DXY trending opposite direction (DXY falling).
        Backtesting placeholder: returns True by default.
        """
        return True

    def _filter_dxy_opposite_short(self) -> bool:
        """
        DXY trending opposite direction (DXY rising).
        Backtesting placeholder: returns True by default.
        """
        return True

    def _is_comex_notice_or_roll(self) -> bool:
        """
        Avoid COMEX Contract rolls / COMEX First Notice.
        Placeholder implementation: returns False by default.
        """
        import datetime
        ts = self.current_candle[0] / 1000
        dt = datetime.datetime.utcfromtimestamp(ts)
        return False

    def _is_news_blackout(self) -> bool:
        """
        FOMC, Non-Farm Payrolls, CPI Release dates.
        Add specific dates to the blackout_dates list to avoid trading on these days.
        """
        import datetime
        ts = self.current_candle[0] / 1000
        dt = datetime.datetime.utcfromtimestamp(ts)
        today = dt.strftime('%Y-%m-%d')

        # Major event dates for Gold: NFP (first Friday of month), FOMC, CPI
        # Example dates placeholder
        blackout_dates = [
            '2024-01-05', # NFP
            '2024-01-11', # CPI
            '2024-01-31', # FOMC
        ]
        
        return today in blackout_dates

    # ─────────────────────────────────────────────
    # CHART OVERLAYS (visible on backtest chart)
    # ─────────────────────────────────────────────
    def after(self):
        """Draw indicators on the chart after each candle."""
        if not np.isnan(self.vars['st_1h'].trend):
            color = '#26a69a' if self.vars['st_bullish'] else '#ef5350'
            self.add_line_to_candle_chart('SuperTrend 1H', self.vars['st_1h'].trend, color=color)

        if not np.isnan(self.vars['st_4h'].trend):
            self.add_line_to_candle_chart('SuperTrend 4H', self.vars['st_4h'].trend, color='#9c27b0')
