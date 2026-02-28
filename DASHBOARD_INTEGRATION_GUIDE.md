# Live Trading Dashboard Integration Guide

## Overview

The Nezuko Live Trading Dashboard provides a real-time interface for monitoring and controlling live trading sessions. It includes:

- **Live Session Control**: Start, pause, resume, and stop trading sessions
- **Real-time Position Monitoring**: View open positions with live PnL updates
- **Order Management**: Track active orders and trade history
- **Performance Analytics**: Monitor key statistics like win rate, total PnL, and trading fees
- **Paper Trading Mode**: Test strategies with simulated orders before trading real money
- **WebSocket Integration**: Real-time data push to dashboard for instant updates

## Quick Start

### Option 1: Standalone HTML Dashboard (Recommended for Testing)

1. **Access the dashboard directly via HTTP:**
   ```
   http://localhost:9001/live-trading.html
   ```

2. **The standalone dashboard provides:**
   - Full UI with all controls and monitoring features
   - WebSocket connection to live trading engine
   - Paper and real trading modes
   - Real-time statistics and order tracking

### Option 2: Vue Component Integration (For Nuxt Dashboard)

If you're using the Nuxt-based dashboard, integrate the Live Trading component:

```vue
<template>
  <div class="dashboard">
    <!-- Your existing components -->
    
    <!-- Add Live Trading Section -->
    <section v-if="showLiveTrading">
      <LiveTradingMarket />
    </section>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import LiveTradingMarket from '@/components/LiveTradingMarket.vue'

const showLiveTrading = ref(true)
</script>
```

## API Endpoints

All endpoints are prefixed with `/live`:

### Start Session
```bash
POST /live/start
Content-Type: application/json

{
  "routes": [
    {
      "symbol": "BTC-USDT",
      "exchange": "Binance Perpetual Futures",
      "timeframe": "1h",
      "strategy": "MyStrategy"
    }
  ],
  "paper_mode": true,
  "config": {
    "exchanges": {
      "Binance Perpetual Futures": {
        "balance": 10000,
        "fee": 0.0004,
        "type": "futures"
      }
    }
  }
}

Response:
{
  "status": "success",
  "message": "Live session started",
  "session_state": {
    "state": "idle",
    "is_running": false,
    "paper_mode": true
  }
}
```

### Stop Session
```bash
POST /live/stop
Response: { "status": "success", "message": "Live session stopped" }
```

### Pause Session
```bash
POST /live/pause
Response: { "status": "success", "message": "Live session paused" }
```

### Resume Session
```bash
POST /live/resume
Response: { "status": "success", "message": "Live session resumed" }
```

### Get Status
```bash
GET /live/status

Response:
{
  "status": "success",
  "data": {
    "is_running": true,
    "state": {
      "state": "running",
      "is_running": true,
      "paper_mode": true,
      "routes": [...]
    },
    "stats": {
      "total_trades": 5,
      "winning_trades": 3,
      "winning_trades": 3,
      "win_rate": 60.0,
      "total_pnl": 125.50,
      "total_fees": 12.00
    }
  }
}
```

### Get Statistics
```bash
GET /live/stats
Response: { "status": "success", "data": { stats } }
```

### Get State
```bash
GET /live/state
Response: { "status": "success", "data": { state } }
```

## WebSocket Messages

The dashboard receives real-time updates via WebSocket at `ws://localhost:9001/ws`:

### Live Status Update
```json
{
  "type": "live_status",
  "data": {
    "status": "running",
    "state": "running",
    "timestamp": 1234567890000,
    "trading_mode": "paper",
    "current_time": 1234567890000,
    "positions": [
      {
        "symbol": "BTC-USDT",
        "qty": 1.5,
        "entry_price": 45000.00,
        "current_price": 45500.00,
        "pnl": 750.00,
        "pnl_percentage": 1.11,
        "type": "long"
      }
    ],
    "active_orders": 2,
    "total_pnl": 750.00,
    "stats": {
      "total_trades": 5,
      "winning_trades": 3,
      "losing_trades": 2,
      "total_fees": 12.00,
      "largest_win": 500.00,
      "largest_loss": -100.00
    }
  }
}
```

### Order Update
```json
{
  "type": "order_update",
  "data": {
    "id": "order_123",
    "symbol": "BTC-USDT",
    "side": "buy",
    "type": "LIMIT",
    "qty": 1.0,
    "price": 45000.00,
    "status": "EXECUTED",
    "filled_qty": 1.0,
    "executed_at": 1234567890000
  }
}
```

### Position Update
```json
{
  "type": "position_update",
  "data": {
    "symbol": "BTC-USDT",
    "qty": 1.5,
    "entry_price": 45000.00,
    "current_price": 45500.00,
    "pnl": 750.00,
    "type": "long"
  }
}
```

## File Structure

```
nezuko/
├── static/
│   ├── live-trading.html          # Standalone dashboard
│   ├── live-trading.css           # Dashboard styles
│   ├── live-trading.js            # Dashboard JavaScript/WebSocket
│   ├── index.html                 # Main Nuxt dashboard
│   └── _nuxt/                     # Compiled Nuxt assets
├── components/
│   └── LiveTradingMarket.vue       # Vue component for integration
├── controllers/
│   └── live_controller.py          # API endpoint handlers
├── modes/
│   └── live_mode.py               # Core live trading engine
├── services/
│   ├── live_broker.py             # Broker service
│   └── binance_data_feed.py        # Real-time data stream
├── routes/
│   └── live.py                    # Route registration
└── exchanges/
    └── binance_driver.py          # Binance API integration
```

## Configuration

### Application Configuration

In your `config.json` or environment setup:

```python
config = {
    'env': {
        'exchanges': {
            'Binance Perpetual Futures': {
                'api_key': 'your_api_key',        # For real trading
                'api_secret': 'your_api_secret',  # For real trading
                'balance': 10000,                 # Starting balance
                'fee': 0.0004,                    # Taker fee
                'type': 'futures',                # 'futures' or 'spot'
                'futures_leverage': 2,
                'futures_leverage_mode': 'cross'
            },
            'Binance Spot': {
                'api_key': 'your_api_key',
                'api_secret': 'your_api_secret',
                'balance': 10000,
                'fee': 0.001,
                'type': 'spot'
            }
        },
        'paper_trading': {
            'slippage': 0.001,           # 0.1% slippage for fills
            'use_mock_data': False,      # Use mock data feed
        }
    }
}
```

### Dashboard Configuration

In the HTML/JavaScript:

```javascript
// Customize trading routes
const routes = [
    {
        symbol: 'BTC-USDT',
        exchange: 'Binance Perpetual Futures',
        timeframe: '1h',
        strategy: 'MyStrategy'
    },
    {
        symbol: 'ETH-USDT',
        exchange: 'Binance Perpetual Futures',
        timeframe: '4h',
        strategy: 'MyStrategy'
    }
];

// Start paper trading session
dashboard.startSession();
```

## Usage Examples

### Start Paper Trading Session
```javascript
// Using the dashboard UI:
1. Click "Start Session" button
2. Dashboard starts streaming candles from Binance
3. Orders are simulated with realistic fills
4. Monitor positions and PnL in real-time
```

### Switch to Real Trading
```javascript
// Using the dashboard UI:
1. Change mode from "Paper Trading" to "Real Trading"
2. Click "Start Session"
3. Confirm the warning dialog
4. Live orders are placed on Binance
```

### Monitor Performance
```javascript
// Get live statistics
GET http://localhost:9001/live/stats

// Response includes:
- Total trades executed
- Win rate percentage
- Total PnL
- Total fees paid
- Largest win/loss
```

### Pause During Market Volatility
```javascript
// Using the dashboard UI:
1. Click "Pause" button
2. Data feed continues, but orders won't execute
3. Monitor market conditions
4. Click "Resume" to continue trading
```

## Security Considerations

⚠️ **IMPORTANT FOR REAL TRADING:**

1. **API Keys**
   - Never commit API keys to version control
   - Use environment variables or secure vaults
   - Rotate keys regularly
   - Use IP whitelisting on exchange

2. **Leverage**
   - Use conservative leverage (1-3x) when starting
   - Always set stop losses
   - Monitor margin levels

3. **Position Sizing**
   - Start with small positions
   - Use risk-per-trade limits
   - Test extensively in paper mode first

4. **Monitoring**
   - Keep the dashboard open during trading
   - Set up alerts for large positions
   - Monitor system logs

5. **Network**
   - Ensure stable internet connection
   - Have backup internet connection ready
   - Monitor connection latency

## Troubleshooting

### Dashboard Won't Connect
```
Issue: "Disconnected" status
Solution:
1. Check if Nezuko server is running: ps aux | grep nezuko
2. Verify port 9001 is accessible
3. Check browser console for errors (F12)
4. Restart the server
```

### Orders Not Filling (Paper Mode)
```
Issue: Orders stuck in pending
Solution:
1. Verify candle data is being received (check WebSocket)
2. Check if limit prices are within candle range
3. Verify slippage configuration
4. Check strategy logic for order placement
```

### Real Trading Issues
```
Issue: API errors or failed orders
Solution:
1. Verify API credentials are correct
2. Check Binance account has sufficient balance
3. Verify order amount meets minimum requirements
4. Check rate limits (Binance has strict limits)
5. Review error logs for specific issue
```

### High Latency
```
Issue: Slow order execution
Solution:
1. Check network latency: ping api.binance.com
2. Use Binance Testnet first for testing
3. Monitor CPU/memory usage
4. Consider using VPS closer to exchange servers
```

## Performance Tips

1. **Paper Trading First**
   - Always test strategies in paper mode
   - Verify logic correctness before real trading
   - Test under different market conditions

2. **Monitoring**
   - Keep dashboard visible during trading
   - Set up email/SMS alerts
   - Monitor system resources

3. **Network**
   - Use wired connection instead of WiFi
   - Keep latency under 100ms
   - Have backup internet ready

4. **Server**
   - Run on dedicated machine
   - Ensure stable power supply
   - Monitor disk space and memory

## Advanced Features

### Custom Callbacks
```python
from nezuko.modes.live_mode import LiveMode

live = LiveMode(routes=routes, paper_mode=True)

# Register callbacks
live.on_position_open(lambda pos: print(f"Position opened: {pos.symbol}"))
live.on_position_close(lambda pos: print(f"Position closed: {pos.symbol}"))
live.on_order_filled(lambda order, price: print(f"Order filled at {price}"))

asyncio.run(live.start())
```

### Custom Data Feeds
```python
from nezuko.services.binance_data_feed import BinanceDataFeed

# Use testnet
feed = BinanceDataFeed(
    exchange_type='futures',
    symbols=['BTC-USDT'],
    testnet=True  # Use Binance Testnet
)
```

### Statistics Tracking
```python
# Get complete statistics
stats = live.get_stats()

print(f"Win Rate: {stats['win_rate']}%")
print(f"Total PnL: ${stats['total_pnl']:.2f}")
print(f"Sharpe Ratio: {calculate_sharpe(stats)}")
```

## Architecture Diagram

```
┌─────────────────────────────────────────┐
│   Live Trading Dashboard (HTML/Vue)      │
│  - Session Controls (Start/Stop/Pause)  │
│  - Position Monitoring                   │
│  - Order Tracking                        │
│  - Performance Analytics                 │
└────────────┬────────────────────────────┘
             │ REST API + WebSocket
             │
┌────────────▼────────────────────────────┐
│   Live Trading Controller (FastAPI)      │
│  - /live/start  /live/stop              │
│  - /live/pause  /live/resume            │
│  - /live/status /live/stats             │
└────────────┬────────────────────────────┘
             │
┌────────────▼────────────────────────────┐
│   LiveMode Engine (Core)                 │
│  - State Management                      │
│  - Strategy Execution                    │
│  - Paper Trade Simulation                │
│  - WebSocket Broadcast                   │
└────────────┬────────────────────────────┘
         │           │
    ┌────▼──┐    ┌───▼─────┐
    │ Broker │    │ DataFeed│
    └────┬──┘    └───┬─────┘
         │           │
    ┌────▼───────────▼──┐
    │  Binance Driver    │
    │  (Real Exchange)   │
    └───────────────────┘
```

## Support and Documentation

- See [LIVE_TRADING_GUIDE.md](./LIVE_TRADING_GUIDE.md) for detailed implementation
- Check [AGENTS.md](./AGENTS.md) for development guidelines
- Review test cases in [tests/test_live_trading.py](./tests/test_live_trading.py)

## Next Steps

1. **Start Paper Trading**: Test with `paper_mode=True`
2. **Monitor Statistics**: Check win rate and PnL metrics
3. **Optimize Strategy**: Adjust parameters based on results
4. **Graduate to Real Trading**: Start with small positions
5. **Automate Monitoring**: Set up alerts and notifications

Happy trading! 🚀
