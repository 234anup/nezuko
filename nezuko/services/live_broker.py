"""
Live Trading Broker Service.

Manages order placement, position tracking, and account monitoring
for live trading with real or paper trading modes.
"""

import asyncio
from typing import Dict, List, Optional, Callable
import numpy as np

import nezuko.helpers as nh
from nezuko.enums import sides
from nezuko.models import Order, Position
from nezuko.config import config
from nezuko.services import logger
from nezuko.store import store


class LiveBroker:
    """Manages live trading operations."""
    
    def __init__(self, exchange_name: str, paper_mode: bool = True):
        """
        Initialize the live broker.
        
        Args:
            exchange_name: Name of the exchange
            paper_mode: If True, use paper trading simulation
        """
        self.exchange_name = exchange_name
        self.paper_mode = paper_mode
        
        # Initialize real driver if not in paper mode
        if not paper_mode:
            from nezuko.exchanges.binance_driver import BinanceDriver
            self.driver = BinanceDriver(exchange_name)
        else:
            self.driver = None
        
        self._order_callbacks: List[Callable] = []
        self._position_callbacks: List[Callable] = []
    
    def on_order_update(self, callback: Callable):
        """Register callback for order updates."""
        self._order_callbacks.append(callback)
    
    def on_position_update(self, callback: Callable):
        """Register callback for position updates."""
        self._position_callbacks.append(callback)
    
    async def place_market_order(
        self,
        symbol: str,
        qty: float,
        current_price: float,
        side: str,
        reduce_only: bool = False
    ) -> Optional[Order]:
        """
        Place a market order.
        
        Args:
            symbol: Trading pair
            qty: Quantity
            current_price: Current market price
            side: 'buy' or 'sell'
            reduce_only: Close position only
            
        Returns:
            Order object or None if failed
        """
        try:
            if self.paper_mode or not self.driver:
                # Simulate in paper trading
                return self._create_paper_order(symbol, qty, current_price, side, 'MARKET')
            else:
                # Real trading
                return await self.driver.market_order(symbol, qty, current_price, side, reduce_only)
                
        except Exception as e:
            logger.error(f"Error placing market order: {e}")
            return None
    
    async def place_limit_order(
        self,
        symbol: str,
        qty: float,
        price: float,
        side: str,
        reduce_only: bool = False
    ) -> Optional[Order]:
        """Place a limit order."""
        try:
            if self.paper_mode or not self.driver:
                return self._create_paper_order(symbol, qty, price, side, 'LIMIT')
            else:
                return await self.driver.limit_order(symbol, qty, price, side, reduce_only)
                
        except Exception as e:
            logger.error(f"Error placing limit order: {e}")
            return None
    
    async def place_stop_order(
        self,
        symbol: str,
        qty: float,
        price: float,
        side: str,
        reduce_only: bool = False
    ) -> Optional[Order]:
        """Place a stop loss order."""
        try:
            if self.paper_mode or not self.driver:
                return self._create_paper_order(symbol, qty, price, side, 'STOP')
            else:
                return await self.driver.stop_order(symbol, qty, price, side, reduce_only)
                
        except Exception as e:
            logger.error(f"Error placing stop order: {e}")
            return None
    
    async def cancel_order(self, symbol: str, order_id: str) -> bool:
        """Cancel an open order."""
        try:
            if not self.paper_mode and self.driver:
                return await self.driver.cancel_order(symbol, order_id)
            return True  # Paper trading - order is canceled immediately
        except Exception as e:
            logger.error(f"Error canceling order: {e}")
            return False
    
    async def cancel_all_orders(self, symbol: str) -> bool:
        """Cancel all open orders for a symbol."""
        try:
            if not self.paper_mode and self.driver:
                return await self.driver.cancel_all_orders(symbol)
            return True
        except Exception as e:
            logger.error(f"Error canceling all orders: {e}")
            return False
    
    async def get_account_balance(self) -> Dict[str, float]:
        """Get account balance."""
        try:
            if not self.paper_mode and self.driver:
                return await self.driver.get_account_balance()
            else:
                # Return paper trading balance from config
                exc_cfg = config['env']['exchanges'].get(self.exchange_name, {})
                return {'USDT': exc_cfg.get('balance', 10000)}
        except Exception as e:
            logger.error(f"Error getting account balance: {e}")
            return {}
    
    async def get_open_positions(self) -> List[Dict]:
        """Get all open positions."""
        try:
            if not self.paper_mode and self.driver:
                return await self.driver.get_open_positions()
            else:
                # Get from store for paper trading
                positions = store.positions.get_all_positions()
                return [
                    {
                        'symbol': p.symbol,
                        'size': p.qty,
                        'entry_price': p.entry_price,
                        'pnl': p.pnl,
                    }
                    for p in positions if p.qty != 0
                ]
        except Exception as e:
            logger.error(f"Error getting positions: {e}")
            return []
    
    async def sync_positions(self):
        """Sync positions with real exchange (real trading only)."""
        if self.paper_mode or not self.driver:
            return
        
        try:
            positions = await self.driver.get_open_positions()
            
            for pos in positions:
                logger.info(f"Position: {pos['symbol']} {pos['size']} @ {pos['entry_price']} (PnL: {pos['pnl']})")
                
                # Notify callbacks
                for callback in self._position_callbacks:
                    callback(pos)
                    
        except Exception as e:
            logger.error(f"Error syncing positions: {e}")
    
    def _create_paper_order(
        self,
        symbol: str,
        qty: float,
        price: float,
        side: str,
        order_type: str
    ) -> Order:
        """Create a paper trading order."""
        import time
        import uuid
        
        order = Order(
            id=str(uuid.uuid4()),
            symbol=symbol,
            side=side,
            type=order_type,
            qty=qty,
            price=price,
            status='PENDING',
            exchange=self.exchange_name,
            created_at=int(time.time() * 1000),
        )
        
        # Add to store
        store.orders.add_order(order)
        
        # Notify callbacks
        for callback in self._order_callbacks:
            callback(order)
        
        logger.info(f"Paper order created: {order_type} {side.upper()} {qty} {symbol} @ {price}")
        return order
    
    async def close(self):
        """Close broker connections."""
        if self.driver:
            await self.driver.close()
