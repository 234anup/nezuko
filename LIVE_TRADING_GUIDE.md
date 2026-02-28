# Live Trading Engine Implementation

## Overview

The Nezuko Live Trading Engine is a production-ready system for executing trading strategies in real-time, with support for both **paper trading** (simulation) and **real trading** on Binance.

## Components

### 1. LiveMode (`nezuko/modes/live_mode.py`)

The core engine that orchestrates live trading sessions:

- **State Management**: Track session state (IDLE, INITIALIZING, RUNNING, PAUSED, STOPPING, STOPPED, ERROR)
- **Data Feed Integration**: Real-time candle streaming from Binance WebSocket
- **Strategy Execution**: Execute trading strategies on incoming candles
- **Paper Trading Simulation**: Realistic order fill simulation with slippage
- **Statistics Tracking**: Monitor trades, PnL, fees, and performance metrics
- **Event Callbacks**: Hook into position open/close and order fill events
- **WebSocket Broadcasting**: Push real-time updates to frontend dashboard

### 2. LiveBroker (`nezuko/services/live_broker.py`)

Abstraction layer for order management:

- **Unified API**: Same interface for paper and real trading
- **Order Placement**: Market, limit, and stop orders
- **Position Tracking**: Monitor open positions and PnL
- **Account Management**: Check balance and account info
- **Event Callbacks**: Notify on order/position updates

### 3. BinanceDriver (`nezuko/exchanges/binance_driver.py`)

Real exchange integration for live trading:

- **API Authentication**: Securely sign requests with API keys
- **Order Management**: Place, cancel, and monitor orders on Binance
- **Account Monitoring**: Fetch real-time balance and positions
- **Error Handling**: Graceful error recovery and logging
- **Async Support**: Non-blocking API calls for performance

### 4. LiveController (`nezuko/controllers/live_controller.py`)

REST API endpoints for live trading control:

- `POST /live/start` - Start a live trading session
- `POST /live/stop` - Stop the session
- `POST /live/pause` - Pause trading (keep data feed running)
- `POST /live/resume` - Resume paused trading
- `GET /live/status` - Get current session status
- `GET /live/stats` - Get trading statistics
- `GET /live/state` - Get session configuration

## Usage

### Paper Trading Example

```python
from nezuko.modes.live_mode import LiveMode

# Define routes
routes = [
    {
        'symbol': 'BTC-USDT',
        'exchange': 'Binance Perpetual Futures',
        'timeframe': '1h',
        'strategy': 'MyStrategy'
    }
]

# Start paper trading
live = LiveMode(
    routes=routes,
    paper_mode=True,  # Simulation mode
    live_config={
        'exchanges': {
            'Binance Perpetual Futures': {
                'balance': 10000,  # Starting balance
                'fee': 0.0004,
                'type': 'futures'
            }
        }
    }
)

# Add callbacks
live.on_position_open(lambda pos: print(f"Position opened: {pos.symbol}"))
live.on_order_filled(lambda order, price: print(f"Order filled: {order.symbol} @ {price}"))

# Start trading
import asyncio
asyncio.run(live.start())
```

### Real Trading Example

```python
# For real trading, use paper_mode=False and provide API credentials
live = LiveMode(
    routes=routes,
    paper_mode=False,  # Real trading
    live_config={
        'exchanges': {
            'Binance Perpetual Futures': {
                'api_key': 'your_api_key',
                'api_secret': 'your_api_secret',
                'balance': 10000,
                'type': 'futures'
            }
        }
    }
)

asyncio.run(live.start())
```

### REST API Example

```bash
# Start a live trading session
curl -X POST http://localhost:9001/live/start \
  -H "Content-Type: application/json" \
  -d '{
    "routes": [{
      "symbol": "BTC-USDT",
      "exchange": "Binance Perpetual Futures",
      "timeframe": "1h",
      "strategy": "MyStrategy"
    }],
    "paper_mode": true
  }'

# Get status
curl http://localhost:9001/live/status

# Pause trading
curl -X POST http://localhost:9001/live/pause

# Resume trading
curl -X POST http://localhost:9001/live/resume

# Stop session
curl -X POST http://localhost:9001/live/stop
```

## Features

### Paper Trading

- Realistic order fill simulation based on candle data
- Configurable slippage to simulate real market conditions
- Position and balance tracking in SQLite
- No real money risk while testing strategies

### Real Trading

- Live order placement on Binance
- Real-time position and balance monitoring
- API key-based authentication
- Async order management

### Risk Management

- Configurable leverage for futures trading
- Fee tracking and accounting
- Position size validation
- Error recovery and reconnection

### Monitoring & Analytics

- Real-time statistics: trades, win rate, PnL
- Position P&L tracking
- Order execution history
- WebSocket push updates to dashboard

### Extensibility

- Event callbacks for custom logic
- Pluggable data feed providers
- Custom candle pipeline support
- Flexible order routing

## Testing

Run the live trading tests:

```bash
pytest tests/test_live_trading.py -v
```

Tests cover:
- LiveMode initialization and state transitions
- Paper trading fill simulation
- Order management and callbacks
- Statistics tracking
- State persistence

## Architecture Diagram

```
┌─────────────────────────────────────────────────┐
│              Dashboard (Frontend)                 │
│           WebSocket Real-time Updates             │
└─────────────────────────────────────────────────┘
                        │
                        │ REST API
                        │
┌─────────────────────────────────────────────────┐
│         Live Trading Controller                   │
│      /live/start, /status, /pause, etc.          │
└─────────────────────────────────────────────────┘
                        │
┌─────────────────────────────────────────────────┐
│             LiveMode (Engine)                     │
│   - State Management                             │
│   - Strategy Execution                           │
│   - Paper Trade Simulation                       │
│   - Order Management                             │
└─────────────────────────────────────────────────┘
           │                    │
           │                    │
    ┌──────▼──────┐      ┌──────▼──────┐
    │ BinanceData │      │ LiveBroker   │
    │ Feed (WS)   │      │ /Orders      │
    └─────────────┘      └──────┬──────┘
                                │
                    ┌──────────────────┐
                    │ BinanceDriver    │
                    │ (Real API Calls) │
                    └──────────────────┘
                            │
                    ┌──────────────────┐
                    │  Binance API     │
                    │  (Real Exchange) │
                    └──────────────────┘
```

## Configuration

### Exchange Configuration

```python
config['env']['exchanges'] = {
    'Binance Perpetual Futures': {
        'api_key': 'your_key',      # For real trading
        'api_secret': 'your_secret', # For real trading
        'balance': 10000,            # Starting balance
        'fee': 0.0004,               # Taker fee
        'type': 'futures',           # 'futures' or 'spot'
        'futures_leverage': 2,       # Leverage (futures only)
        'futures_leverage_mode': 'cross'  # 'cross' or 'isolated'
    }
}
```

### Paper Trading Configuration

```python
config['env']['paper_trading'] = {
    'slippage': 0.001,  # 0.1% slippage on fills
    'use_mock_data': False,  # Use mock data feed instead of real
}
```

## Important Notes

1. **API Keys**: Store securely, never commit to repository
2. **Leverage**: Use cautiously, high leverage increases risk
3. **Position Sizing**: Always validate order quantities
4. **Testing**: Always test strategies in paper mode first
5. **Monitoring**: Monitor live sessions actively, especially in real trading
6. **Fees**: Account for trading fees in PnL calculations

## Roadmap

- [ ] Multi-exchange support (Bybit, OKX, etc.)
- [ ] Advanced risk management (max loss, position size limits)
- [ ] Order linking (bracket orders, OCO orders)
- [ ] Grid and DCA strategies
- [ ] Live trading metrics dashboard
- [ ] Trade logging and replay
- [ ] ML-based position sizing
- [ ] Automated rebalancing

## Troubleshooting

### API Connection Issues

```
Error: Connection refused
Solution: Check API key/secret, ensure Binance is not rate limiting
```

### Order Fill Issues (Paper Mode)

```
Orders not filling?
- Check candle data is being received
- Verify limit prices are within candle range
- Check slippage configuration
```

### State Stuck

```
Session stuck in INITIALIZING?
- Check logs for warmup candle fetch errors
- Verify strategy initialization
- Restart the session
```

## Support

For issues, questions, or contributions, please refer to the AGENTS.md guide and the main README.md.
