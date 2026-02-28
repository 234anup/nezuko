"""
Live Binance Exchange Driver for Real Trading.

Integrates with Binance REST API for:
- Placing and canceling orders
- Monitoring account balance
- Tracking real-time positions
- Fetching account information
"""

import aiohttp
import hashlib
import hmac
import time
from typing import Dict, List, Optional, Union
from datetime import datetime

import nezuko.helpers as nh
from nezuko.models import Order
from nezuko.enums import sides
from nezuko.config import config
from nezuko.services import logger


class BinanceDriver:
    """Live trading driver for Binance Exchange."""
    
    BASE_URL_FUTURES = 'https://fapi.binance.com'
    BASE_URL_SPOT = 'https://api.binance.com'
    
    def __init__(self, exchange_name: str = 'Binance Perpetual Futures'):
        """
        Initialize Binance driver.
        
        Args:
            exchange_name: Name of exchange (determines if futures or spot)
        """
        self.exchange_name = exchange_name
        self.is_futures = 'futures' in exchange_name.lower() or 'perpetual' in exchange_name.lower()
        self.base_url = self.BASE_URL_FUTURES if self.is_futures else self.BASE_URL_SPOT
        
        # Get API credentials from config
        exchange_config = config['env']['exchanges'].get(exchange_name, {})
        self.api_key = exchange_config.get('api_key', '')
        self.api_secret = exchange_config.get('api_secret', '')
        
        if not self.api_key or not self.api_secret:
            logger.warning(f"No API credentials found for {exchange_name}. Live trading disabled.")
        
        self.session: Optional[aiohttp.ClientSession] = None
        
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create HTTP session."""
        if self.session is None:
            self.session = aiohttp.ClientSession()
        return self.session
    
    async def _request(self, method: str, endpoint: str, params: Dict = None, data: Dict = None) -> Dict:
        """
        Make authenticated request to Binance API.
        
        Args:
            method: HTTP method (GET, POST, DELETE, etc.)
            endpoint: API endpoint path
            params: Query parameters
            data: Request body for POST
            
        Returns:
            Response JSON as dictionary
        """
        try:
            session = await self._get_session()
            
            # Build request
            url = f"{self.base_url}{endpoint}"
            headers = {'X-MBX-APIKEY': self.api_key}
            
            # Add timestamp for authentication
            timestamp = int(time.time() * 1000)
            if params is None:
                params = {}
            params['timestamp'] = timestamp
            
            # Sign request
            query_string = '&'.join([f"{k}={v}" for k, v in sorted(params.items())])
            signature = hmac.new(
                self.api_secret.encode(),
                query_string.encode(),
                hashlib.sha256
            ).hexdigest()
            params['signature'] = signature
            
            # Make request
            async with session.request(method, url, params=params, headers=headers) as resp:
                if resp.status == 200:
                    return await resp.json()
                else:
                    error_text = await resp.text()
                    logger.error(f"Binance API error ({resp.status}): {error_text}")
                    raise Exception(f"Binance API error: {error_text}")
                    
        except Exception as e:
            logger.error(f"Request failed: {e}")
            raise
    
    async def market_order(
        self,
        symbol: str,
        qty: float,
        current_price: float,
        side: str,
        reduce_only: bool = False
    ) -> Optional[Order]:
        """
        Place a market order on Binance.
        
        Args:
            symbol: Trading pair (e.g., 'BTC-USDT', 'ETHUSDT')
            qty: Order quantity
            current_price: Current price (informational)
            side: 'buy' or 'sell'
            reduce_only: Close position only (for futures)
            
        Returns:
            Order object if successful, None otherwise
        """
        try:
            if not self.api_key:
                logger.error("No API key configured. Cannot place real orders.")
                return None
            
            # Convert symbol format (BTC-USDT -> BTCUSDT)
            binance_symbol = symbol.replace('-', '')
            
            params = {
                'symbol': binance_symbol,
                'side': side.upper(),
                'type': 'MARKET',
                'quantity': qty,
            }
            
            if self.is_futures:
                params['reduceOnly'] = reduce_only
            
            endpoint = '/fapi/v1/order' if self.is_futures else '/api/v3/order'
            response = await self._request('POST', endpoint, params=params)
            
            # Create Order object from response
            order = Order(
                id=response.get('orderId'),
                symbol=symbol,
                side=side,
                type='MARKET',
                qty=qty,
                price=current_price,
                status='EXECUTED',
                exchange=self.exchange_name,
            )
            
            logger.info(f"Market order placed: {side.upper()} {qty} {symbol} at {current_price}")
            return order
            
        except Exception as e:
            logger.error(f"Error placing market order: {e}")
            return None
    
    async def limit_order(
        self,
        symbol: str,
        qty: float,
        price: float,
        side: str,
        reduce_only: bool = False
    ) -> Optional[Order]:
        """
        Place a limit order on Binance.
        
        Args:
            symbol: Trading pair
            qty: Order quantity
            price: Limit price
            side: 'buy' or 'sell'
            reduce_only: Close position only
            
        Returns:
            Order object if successful
        """
        try:
            if not self.api_key:
                logger.error("No API key configured. Cannot place real orders.")
                return None
            
            binance_symbol = symbol.replace('-', '')
            
            params = {
                'symbol': binance_symbol,
                'side': side.upper(),
                'type': 'LIMIT',
                'quantity': qty,
                'price': price,
                'timeInForce': 'GTC',  # Good til canceled
            }
            
            if self.is_futures:
                params['reduceOnly'] = reduce_only
            
            endpoint = '/fapi/v1/order' if self.is_futures else '/api/v3/order'
            response = await self._request('POST', endpoint, params=params)
            
            order = Order(
                id=response.get('orderId'),
                symbol=symbol,
                side=side,
                type='LIMIT',
                qty=qty,
                price=price,
                status='PENDING',
                exchange=self.exchange_name,
            )
            
            logger.info(f"Limit order placed: {side.upper()} {qty} {symbol} @ {price}")
            return order
            
        except Exception as e:
            logger.error(f"Error placing limit order: {e}")
            return None
    
    async def stop_order(
        self,
        symbol: str,
        qty: float,
        price: float,
        side: str,
        reduce_only: bool = False
    ) -> Optional[Order]:
        """
        Place a stop loss order on Binance.
        
        Args:
            symbol: Trading pair
            qty: Order quantity
            price: Stop price
            side: 'buy' or 'sell'
            reduce_only: Close position only
            
        Returns:
            Order object if successful
        """
        try:
            if not self.api_key:
                logger.error("No API key configured. Cannot place real orders.")
                return None
            
            binance_symbol = symbol.replace('-', '')
            
            params = {
                'symbol': binance_symbol,
                'side': side.upper(),
                'type': 'STOP_MARKET' if self.is_futures else 'STOP_LOSS',
                'quantity': qty,
            }
            
            if self.is_futures:
                params['stopPrice'] = price
                params['reduceOnly'] = reduce_only
            else:
                params['stopPrice'] = price
            
            endpoint = '/fapi/v1/order' if self.is_futures else '/api/v3/order'
            response = await self._request('POST', endpoint, params=params)
            
            order = Order(
                id=response.get('orderId'),
                symbol=symbol,
                side=side,
                type='STOP',
                qty=qty,
                price=price,
                status='PENDING',
                exchange=self.exchange_name,
            )
            
            logger.info(f"Stop order placed: {side.upper()} {qty} {symbol} @ {price}")
            return order
            
        except Exception as e:
            logger.error(f"Error placing stop order: {e}")
            return None
    
    async def cancel_order(self, symbol: str, order_id: str) -> bool:
        """Cancel an open order."""
        try:
            if not self.api_key:
                return False
            
            binance_symbol = symbol.replace('-', '')
            params = {
                'symbol': binance_symbol,
                'orderId': order_id,
            }
            
            endpoint = '/fapi/v1/order' if self.is_futures else '/api/v3/order'
            await self._request('DELETE', endpoint, params=params)
            
            logger.info(f"Order {order_id} canceled")
            return True
            
        except Exception as e:
            logger.error(f"Error canceling order: {e}")
            return False
    
    async def cancel_all_orders(self, symbol: str) -> bool:
        """Cancel all open orders for a symbol."""
        try:
            if not self.api_key:
                return False
            
            binance_symbol = symbol.replace('-', '')
            params = {'symbol': binance_symbol}
            
            endpoint = '/fapi/v1/allOpenOrders' if self.is_futures else '/api/v3/openOrders'
            await self._request('DELETE', endpoint, params=params)
            
            logger.info(f"All orders canceled for {symbol}")
            return True
            
        except Exception as e:
            logger.error(f"Error canceling all orders: {e}")
            return False
    
    async def get_account_balance(self) -> Dict[str, float]:
        """Get current account balance."""
        try:
            if not self.api_key:
                return {}
            
            endpoint = '/fapi/v2/account' if self.is_futures else '/api/v3/account'
            response = await self._request('GET', endpoint)
            
            # Parse balance from response
            balance = {}
            if self.is_futures:
                for asset in response.get('assets', []):
                    if float(asset['walletBalance']) > 0:
                        balance[asset['asset']] = float(asset['walletBalance'])
            else:
                for asset in response.get('balances', []):
                    if float(asset['free']) > 0 or float(asset['locked']) > 0:
                        balance[asset['asset']] = float(asset['free']) + float(asset['locked'])
            
            return balance
            
        except Exception as e:
            logger.error(f"Error getting account balance: {e}")
            return {}
    
    async def get_open_positions(self) -> List[Dict]:
        """Get all open positions (futures only)."""
        if not self.is_futures:
            return []
        
        try:
            if not self.api_key:
                return []
            
            response = await self._request('GET', '/fapi/v2/positionRisk')
            
            positions = []
            for pos in response:
                if float(pos['positionAmt']) != 0:
                    positions.append({
                        'symbol': pos['symbol'],
                        'size': float(pos['positionAmt']),
                        'entry_price': float(pos['entryPrice']),
                        'mark_price': float(pos['markPrice']),
                        'pnl': float(pos['unRealizedProfit']),
                    })
            
            return positions
            
        except Exception as e:
            logger.error(f"Error getting positions: {e}")
            return []
    
    async def close(self):
        """Close HTTP session."""
        if self.session:
            await self.session.close()
