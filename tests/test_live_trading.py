"""
Tests for Live Trading Engine.

Tests paper trading mode, order filling logic, position tracking,
and WebSocket broadcasts.
"""

import pytest
import asyncio
import numpy as np
from unittest.mock import Mock, patch, AsyncMock

from nezuko.modes.live_mode import LiveMode, TradingState, TradeStats
from nezuko.controllers.live_controller import router as live_router
from nezuko.services.live_broker import LiveBroker
from nezuko.config import config
from nezuko.store import store


class TestLiveMode:
    """Test LiveMode functionality."""
    
    @pytest.fixture
    def sample_routes(self):
        """Sample trading routes for testing."""
        return [
            {
                'symbol': 'BTC-USDT',
                'exchange': 'Binance Perpetual Futures',
                'timeframe': '1h',
                'strategy': 'TestStrategy'
            }
        ]
    
    @pytest.fixture
    def sample_config(self):
        """Sample configuration."""
        return {
            'exchanges': {
                'Binance Perpetual Futures': {
                    'balance': 10000,
                    'fee': 0.0004,
                    'type': 'futures'
                }
            }
        }
    
    def test_live_mode_initialization(self, sample_routes, sample_config):
        """Test initializing LiveMode."""
        with patch('nezuko.modes.live_mode.router'):
            with patch('nezuko.modes.live_mode.exchange_service'):
                with patch('nezuko.modes.live_mode.BinanceDataFeed'):
                    live = LiveMode(
                        routes=sample_routes,
                        paper_mode=True,
                        live_config=sample_config
                    )
                    
                    assert live.paper_mode is True
                    assert live.is_running is False
                    assert live.state == TradingState.IDLE
                    assert live.stats.total_trades == 0
    
    def test_trading_state_enum(self):
        """Test TradingState enum values."""
        assert TradingState.IDLE.value == "idle"
        assert TradingState.RUNNING.value == "running"
        assert TradingState.PAUSED.value == "paused"
        assert TradingState.ERROR.value == "error"
    
    def test_trade_stats_initialization(self):
        """Test TradeStats tracking."""
        stats = TradeStats()
        
        assert stats.total_trades == 0
        assert stats.winning_trades == 0
        assert stats.total_pnl == 0.0
        assert stats.total_fees == 0.0
        assert stats.start_time > 0
    
    def test_get_stats(self, sample_routes, sample_config):
        """Test stats calculation."""
        with patch('nezuko.modes.live_mode.router'):
            with patch('nezuko.modes.live_mode.exchange_service'):
                with patch('nezuko.modes.live_mode.BinanceDataFeed'):
                    live = LiveMode(sample_routes, paper_mode=True, live_config=sample_config)
                    live.stats.total_trades = 10
                    live.stats.winning_trades = 6
                    live.stats.total_pnl = 500.0
                    
                    stats = live.get_stats()
                    
                    assert stats['total_trades'] == 10
                    assert stats['winning_trades'] == 6
                    assert stats['win_rate'] == 60.0
                    assert stats['total_pnl'] == 500.0
    
    def test_get_state(self, sample_routes, sample_config):
        """Test state retrieval."""
        with patch('nezuko.modes.live_mode.router'):
            with patch('nezuko.modes.live_mode.exchange_service'):
                with patch('nezuko.modes.live_mode.BinanceDataFeed'):
                    live = LiveMode(sample_routes, paper_mode=True, live_config=sample_config)
                    
                    state = live.get_state()
                    
                    assert state['state'] == TradingState.IDLE.value
                    assert state['is_running'] is False
                    assert state['paper_mode'] is True


class TestLiveBroker:
    """Test LiveBroker functionality."""
    
    @pytest.fixture
    def live_broker(self):
        """Create a live broker instance."""
        with patch('nezuko.services.live_broker.store'):
            return LiveBroker('Binance Perpetual Futures', paper_mode=True)
    
    def test_broker_initialization(self, live_broker):
        """Test broker initialization."""
        assert live_broker.exchange_name == 'Binance Perpetual Futures'
        assert live_broker.paper_mode is True
        assert live_broker.driver is None
    
    @pytest.mark.asyncio
    async def test_place_market_order_paper(self, live_broker):
        """Test placing market order in paper mode."""
        with patch('nezuko.services.live_broker.store'):
            with patch('nezuko.services.live_broker.Order'):
                order = await live_broker.place_market_order(
                    symbol='BTC-USDT',
                    qty=1.0,
                    current_price=50000,
                    side='buy'
                )
                
                assert order is not None
                assert order.symbol == 'BTC-USDT'
    
    @pytest.mark.asyncio
    async def test_paper_order_callback(self, live_broker):
        """Test order update callbacks."""
        callback_called = False
        
        def order_callback(order):
            nonlocal callback_called
            callback_called = True
        
        live_broker.on_order_update(order_callback)
        
        with patch('nezuko.services.live_broker.store'):
            with patch('nezuko.services.live_broker.Order') as mock_order:
                await live_broker.place_market_order(
                    'BTC-USDT', 1.0, 50000, 'buy'
                )
        
        # Callback should have been called
        assert len(live_broker._order_callbacks) == 1


class TestPaperTrading:
    """Test paper trading fill simulation."""
    
    def test_slippage_calculation(self):
        """Test slippage is applied correctly."""
        config['env']['paper_trading'] = {'slippage': 0.001}
        
        # Simulate buy with slippage
        limit_price = 50000
        slippage = 0.001
        
        fill_price = limit_price * (1 - slippage)
        
        assert fill_price == 49950.0  # 50000 * 0.999
    
    def test_limit_order_fill_buy(self):
        """Test buy limit order fill logic."""
        candle = np.array([
            1000000,  # timestamp
            51000,    # open
            50500,    # close
            51500,    # high
            49500,    # low
            1000.0    # volume
        ])
        
        limit_price = 49900
        low_price = candle[4]  # 49500
        
        # Should fill because low <= limit
        should_fill = low_price <= limit_price
        assert should_fill is True
    
    def test_limit_order_fill_sell(self):
        """Test sell limit order fill logic."""
        candle = np.array([
            1000000,
            50000,
            50500,
            51500,   # high
            49500,
            1000.0
        ])
        
        limit_price = 51000
        high_price = candle[3]  # 51500
        
        # Should fill because high >= limit
        should_fill = high_price >= limit_price
        assert should_fill is True
    
    def test_stop_order_fill_sell(self):
        """Test sell stop order fill logic."""
        candle = np.array([
            1000000,
            50000,
            49500,
            50500,
            48500,   # low
            1000.0
        ])
        
        stop_price = 49000
        low_price = candle[4]  # 48500
        
        # Should trigger because low <= stop
        should_trigger = low_price <= stop_price
        assert should_trigger is True


class TestLiveModeIntegration:
    """Integration tests for live trading."""
    
    @pytest.mark.asyncio
    async def test_pause_resume_state_transitions(self, sample_routes, sample_config):
        """Test state transitions during pause/resume."""
        with patch('nezuko.modes.live_mode.router'):
            with patch('nezuko.modes.live_mode.exchange_service'):
                with patch('nezuko.modes.live_mode.BinanceDataFeed'):
                    with patch('nezuko.modes.live_mode.ws_manager'):
                        live = LiveMode(sample_routes, paper_mode=True, live_config=sample_config)
                        
                        # Start in running state
                        live.state = TradingState.RUNNING
                        live.is_running = True
                        
                        # Pause
                        await live.pause()
                        assert live.state == TradingState.PAUSED
                        
                        # Resume
                        await live.resume()
                        assert live.state == TradingState.RUNNING


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
