from nezuko.strategies import Strategy
import nezuko.indicators as ta
from nezuko import utils


class y(Strategy):
    """
    Simple strategy: opens a long every 3 candles with fixed SL/TP.
    """

    def hyperparameters(self):
        return [
            {'name': 'stop_loss_pct', 'type': float, 'min': 1, 'max': 10, 'default': 5},
            {'name': 'take_profit_pct', 'type': float, 'min': 1, 'max': 20, 'default': 10},
        ]

    def should_long(self) -> bool:
        # Open a long every 3 candles (when no position is open)
        return self.index % 3 == 0

    def should_short(self) -> bool:
        return False

    def go_long(self):
        # Use full available margin, set SL and TP as percentage of entry
        qty = utils.size_to_qty(
            self.balance * 0.5,
            self.price,
            fee_rate=self.fee_rate
        )
        self.buy = qty, self.price

    def go_short(self):
        pass

    def update_position(self):
        # Set stop-loss and take-profit if not set
        if self.is_long and self.position.sl is None:
            sl_price = self.position.entry_price * (1 - self.hp['stop_loss_pct'] / 100)
            tp_price = self.position.entry_price * (1 + self.hp['take_profit_pct'] / 100)
            self.stop_loss = self.position.qty, sl_price
            self.take_profit = self.position.qty, tp_price

    def should_cancel_entry(self) -> bool:
        return False