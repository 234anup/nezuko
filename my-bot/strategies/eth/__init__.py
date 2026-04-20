from nezuko.strategies import Strategy
import nezuko.indicators as ta
import nezuko.helpers as nh
import numpy as np


class eth(Strategy):

    def hyperparameters(self):
        return [
            {'name': 'atr_period',        'type': int,   'min': 5,    'max': 30,   'default': 14},
            {'name': 'st_multiplier',      'type': float, 'min': 1.0,  'max': 8.0,  'default': 3.0},
            {'name': 'ma_period',          'type': int,   'min': 50,   'max': 300,  'default': 200},
            {'name': 'vol_avg_period',     'type': int,   'min': 10,   'max': 50,   'default': 20},
            {'name': 'risk_pct',           'type': float, 'min': 0.5,  'max': 3.0,  'default': 1.0},
            {'name': 'atr_sl_multiplier',  'type': float, 'min': 1.0,  'max': 6.0,  'default': 3.0},
            {'name': 'partial_close_r',    'type': float, 'min': 1.0,  'max': 4.0,  'default': 2.0},
            {'name': 'partial_close_pct',  'type': float, 'min': 0.25, 'max': 0.75, 'default': 0.5},
        ]

    def before(self):
        self.vars['st'] = ta.supertrend(
            self.candles,
            period=self.hp['atr_period'],
            factor=self.hp['st_multiplier']
        )
        self.vars['st_4h'] = ta.supertrend(
            self.candles,
            period=self.hp['atr_period'] * 4,
            factor=self.hp['st_multiplier']
        )
        self.vars['atr'] = ta.atr(self.candles, period=self.hp['atr_period'])
        self.vars['ma200'] = ta.sma(self.candles, period=self.hp['ma_period'])
        self.vars['vol_avg'] = ta.sma(self.candles, period=self.hp['vol_avg_period'], source_type='volume')
        self.vars['current_volume'] = self.candles[-1][5]

        st = self.vars['st']
        self.vars['st_bullish'] = self.price > st.trend
        self.vars['st_bearish'] = self.price < st.trend
        self.vars['st_flipped'] = st.changed == 1

        if self.is_long or self.is_short:
            if 'entry_atr' not in self.vars or self.vars.get('entry_atr') is None:
                self.vars['entry_atr'] = self.vars['atr']
                self.vars['partial_taken'] = False
                self.vars['breakeven_set'] = False

    def should_long(self) -> bool:
        if not self.vars['st_flipped'] or not self.vars['st_bullish']:
            return False
        if self.price <= self.vars['ma200']:
            return False
        if self.vars['current_volume'] <= self.vars['vol_avg']:
            return False
        return True

    def should_short(self) -> bool:
        if not self.vars['st_flipped'] or not self.vars['st_bearish']:
            return False
        if self.price >= self.vars['ma200']:
            return False
        if self.vars['current_volume'] <= self.vars['vol_avg']:
            return False
        return True

    def go_long(self):
        atr_val = self.vars['atr']
        sl_distance = self.hp['atr_sl_multiplier'] * atr_val
        sl_price = self.price - sl_distance

        risk_amount = self.balance * (self.hp['risk_pct'] / 100)
        qty = max(risk_amount / sl_distance, 0.001)

        self.buy = qty, self.price
        self.stop_loss = qty, sl_price

        self.vars['entry_atr'] = atr_val
        self.vars['partial_taken'] = False
        self.vars['breakeven_set'] = False

    def go_short(self):
        atr_val = self.vars['atr']
        sl_distance = self.hp['atr_sl_multiplier'] * atr_val
        sl_price = self.price + sl_distance

        risk_amount = self.balance * (self.hp['risk_pct'] / 100)
        qty = max(risk_amount / sl_distance, 0.001)

        self.sell = qty, self.price
        self.stop_loss = qty, sl_price

        self.vars['entry_atr'] = atr_val
        self.vars['partial_taken'] = False
        self.vars['breakeven_set'] = False

    def update_position(self):
        entry_price = self.position.entry_price
        entry_atr = self.vars.get('entry_atr', self.vars['atr'])
        r_value = self.hp['atr_sl_multiplier'] * entry_atr

        if self.is_long:
            current_pnl = self.price - entry_price

            if current_pnl >= r_value and not self.vars.get('breakeven_set', False):
                self.stop_loss = self.position.qty, entry_price
                self.vars['breakeven_set'] = True

            if current_pnl >= (self.hp['partial_close_r'] * r_value) and not self.vars.get('partial_taken', False):
                close_qty = abs(self.position.qty) * self.hp['partial_close_pct']
                self.take_profit = close_qty, self.price
                self.vars['partial_taken'] = True

            if self.vars.get('partial_taken', False):
                st_4h = self.vars['st_4h']
                if st_4h.trend < self.price:
                    trail_price = st_4h.trend
                    current_sl = entry_price if self.vars.get('breakeven_set') else (entry_price - r_value)
                    if trail_price > current_sl:
                        self.stop_loss = self.position.qty, trail_price

        elif self.is_short:
            current_pnl = entry_price - self.price

            if current_pnl >= r_value and not self.vars.get('breakeven_set', False):
                self.stop_loss = self.position.qty, entry_price
                self.vars['breakeven_set'] = True

            if current_pnl >= (self.hp['partial_close_r'] * r_value) and not self.vars.get('partial_taken', False):
                close_qty = abs(self.position.qty) * self.hp['partial_close_pct']
                self.take_profit = close_qty, self.price
                self.vars['partial_taken'] = True

            if self.vars.get('partial_taken', False):
                st_4h = self.vars['st_4h']
                if st_4h.trend > self.price:
                    trail_price = st_4h.trend
                    current_sl = entry_price if self.vars.get('breakeven_set') else (entry_price + r_value)
                    if trail_price < current_sl:
                        self.stop_loss = self.position.qty, trail_price

    def should_cancel_entry(self) -> bool:
        return True

    def after(self):
        if not np.isnan(self.vars['st'].trend):
            color = '#26a69a' if self.vars['st_bullish'] else '#ef5350'
            self.add_line_to_candle_chart('SuperTrend', self.vars['st'].trend, color=color)

        if not np.isnan(self.vars['ma200']):
            self.add_line_to_candle_chart('200 SMA', self.vars['ma200'], color='#ff9800')

        if not np.isnan(self.vars['st_4h'].trend):
            self.add_line_to_candle_chart('SuperTrend 4H', self.vars['st_4h'].trend, color='#9c27b0')
