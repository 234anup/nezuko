<template>
  <div class="live-trading-main">
    <!-- Header -->
    <div class="lt-header">
      <div class="lt-header-left">
        <h1 class="lt-title">Live Trading Market</h1>
        <span :class="['lt-status', { connected: isConnected, disconnected: !isConnected }]">
          {{ isConnected ? '● Connected' : '● Disconnected' }}
        </span>
      </div>
      <div class="lt-header-right">
        <span class="lt-mode" :class="{ paper: paperMode, real: !paperMode }">
          {{ paperMode ? '📄 Paper Mode' : '⚠️ Real Trading' }}
        </span>
      </div>
    </div>

    <!-- Main Grid -->
    <div class="lt-grid">
      <!-- Left Panel - Controls -->
      <div class="lt-left-panel">
        <div class="lt-card">
          <h2>Session Control</h2>
          
          <div class="lt-form-group">
            <label>Trading Mode</label>
            <select v-model="paperMode" @change="updateMode" class="lt-select">
              <option :value="true">Paper Trading (Simulation)</option>
              <option :value="false">Real Trading (CAUTION)</option>
            </select>
          </div>

          <div class="lt-button-group">
            <button 
              @click="startSession" 
              :disabled="sessionActive"
              class="lt-btn lt-btn-success"
            >
              ▶ Start
            </button>
            <button 
              @click="pauseSession" 
              :disabled="!sessionActive"
              class="lt-btn lt-btn-warning"
            >
              ⏸ Pause
            </button>
            <button 
              @click="resumeSession" 
              :disabled="!sessionActive"
              class="lt-btn lt-btn-info"
            >
              ▶ Resume
            </button>
            <button 
              @click="stopSession" 
              :disabled="!sessionActive"
              class="lt-btn lt-btn-danger"
            >
              ⏹ Stop
            </button>
          </div>
        </div>

        <!-- Quick Stats -->
        <div class="lt-card lt-stats">
          <h2>Statistics</h2>
          <div class="lt-stat-item">
            <span>Total Trades</span>
            <span class="lt-stat-value">{{ stats.total_trades || 0 }}</span>
          </div>
          <div class="lt-stat-item">
            <span>Win Rate</span>
            <span class="lt-stat-value">{{ winRate }}%</span>
          </div>
          <div class="lt-stat-item">
            <span>Total PnL</span>
            <span class="lt-stat-value" :class="{ positive: stats.total_pnl >= 0, negative: stats.total_pnl < 0 }">
              ${{ parseFloat(stats.total_pnl || 0).toFixed(2) }}
            </span>
          </div>
          <div class="lt-stat-item">
            <span>Total Fees</span>
            <span class="lt-stat-value">${{ parseFloat(stats.total_fees || 0).toFixed(2) }}</span>
          </div>
        </div>
      </div>

      <!-- Center Panel - Market Data -->
      <div class="lt-center-panel">
        <!-- Positions -->
        <div class="lt-card">
          <h2>Open Positions</h2>
          <div v-if="Object.keys(positions).length === 0" class="lt-empty">
            No open positions
          </div>
          <div v-else class="lt-positions-grid">
            <div 
              v-for="(position, symbol) in positions" 
              :key="symbol"
              class="lt-position-card"
            >
              <div class="lt-position-header">
                <span class="lt-symbol">{{ symbol }}</span>
                <span class="lt-position-type">{{ position.type }}</span>
              </div>
              <div class="lt-position-detail">
                <span>Size:</span>
                <span>{{ parseFloat(position.qty).toFixed(4) }}</span>
              </div>
              <div class="lt-position-detail">
                <span>Entry:</span>
                <span>${{ parseFloat(position.entry_price).toFixed(2) }}</span>
              </div>
              <div class="lt-position-detail">
                <span>Current:</span>
                <span>${{ parseFloat(position.current_price).toFixed(2) }}</span>
              </div>
              <div class="lt-position-pnl">
                <span>PnL:</span>
                <span :class="{ positive: position.pnl >= 0, negative: position.pnl < 0 }">
                  ${{ parseFloat(position.pnl).toFixed(2) }}
                </span>
              </div>
            </div>
          </div>
        </div>

        <!-- Active Orders -->
        <div class="lt-card">
          <h2>Active Orders</h2>
          <div v-if="Object.keys(orders).length === 0" class="lt-empty">
            No active orders
          </div>
          <div v-else class="lt-orders-table">
            <div class="lt-table-header">
              <div>Symbol</div>
              <div>Side</div>
              <div>Type</div>
              <div>Qty</div>
              <div>Price</div>
              <div>Status</div>
            </div>
            <div 
              v-for="(order, id) in orders" 
              :key="id"
              class="lt-table-row"
            >
              <div><strong>{{ order.symbol }}</strong></div>
              <div>{{ order.side.toUpperCase() }}</div>
              <div>{{ order.type }}</div>
              <div>{{ parseFloat(order.qty).toFixed(4) }}</div>
              <div>${{ parseFloat(order.price).toFixed(2) }}</div>
              <div>
                <span :class="['lt-status-badge', `status-${order.status.toLowerCase()}`]">
                  {{ order.status }}
                </span>
              </div>
            </div>
          </div>
        </div>

        <!-- Trade History -->
        <div class="lt-card">
          <h2>Recent Trades</h2>
          <div v-if="tradeHistory.length === 0" class="lt-empty">
            No trade history
          </div>
          <div v-else class="lt-history-table">
            <div class="lt-table-header">
              <div>Time</div>
              <div>Symbol</div>
              <div>Side</div>
              <div>Qty</div>
              <div>Price</div>
              <div>PnL</div>
            </div>
            <div 
              v-for="(trade, idx) in tradeHistory.slice(0, 10)" 
              :key="idx"
              class="lt-table-row"
            >
              <div>{{ formatTime(trade.filledAt) }}</div>
              <div><strong>{{ trade.symbol }}</strong></div>
              <div>{{ trade.side.toUpperCase() }}</div>
              <div>{{ parseFloat(trade.qty).toFixed(4) }}</div>
              <div>${{ parseFloat(trade.price).toFixed(2) }}</div>
              <div :class="{ positive: trade.pnl >= 0, negative: trade.pnl < 0 }">
                ${{ parseFloat(trade.pnl || 0).toFixed(2) }}
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Right Panel - Log -->
      <div class="lt-right-panel">
        <div class="lt-card lt-log-card">
          <div class="lt-log-header">
            <h2>Session Log</h2>
            <button @click="clearLogs" class="lt-btn-small">Clear</button>
          </div>
          <div class="lt-log-content">
            <div 
              v-for="(entry, idx) in logs" 
              :key="idx"
              :class="['lt-log-entry', `log-${entry.type}`]"
            >
              [{{ entry.time }}] {{ entry.message }}
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Real Trading Modal -->
    <div v-if="showRealTradingModal" class="lt-modal-overlay" @click.self="closeModal">
      <div class="lt-modal">
        <h2>⚠️ Real Trading Warning</h2>
        <p>You are about to enable <strong>REAL TRADING</strong> on Binance.</p>
        <div class="lt-warning-list">
          <p>✓ This will place real orders with real money</p>
          <p>✓ Always test extensively in paper mode first</p>
          <p>✓ Ensure API keys are correct and secure</p>
          <p>✓ Monitor the session actively</p>
        </div>
        <div class="lt-modal-buttons">
          <button @click="proceedReal" class="lt-btn lt-btn-danger">Continue to Real Trading</button>
          <button @click="closeModal" class="lt-btn lt-btn-secondary">Cancel</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'

// Reactive state
const isConnected = ref(false)
const sessionActive = ref(false)
const paperMode = ref(true)
const positions = ref({})
const orders = ref({})
const stats = ref({})
const tradeHistory = ref([])
const logs = ref([])
const showRealTradingModal = ref(false)

const baseUrl = typeof window !== 'undefined' ? window.location.origin : ''
const apiUrl = `${baseUrl}/live`

// Computed properties
const winRate = computed(() => {
  if (!stats.value.total_trades || stats.value.total_trades === 0) return 0
  return ((stats.value.winning_trades || 0) / stats.value.total_trades * 100).toFixed(1)
})

// Methods
const log = (message, type = 'info') => {
  const time = new Date().toLocaleTimeString()
  logs.value.unshift({ message, type, time })
  if (logs.value.length > 50) logs.value.pop()
}

const clearLogs = () => {
  logs.value = []
}

const updateMode = () => {
  // Mode changed, update UI
}

const formatTime = (date) => {
  return new Date(date).toLocaleTimeString()
}

const startSession = async () => {
  if (!paperMode.value) {
    showRealTradingModal.value = true
    return
  }
  await doStartSession()
}

const proceedReal = async () => {
  showRealTradingModal.value = false
  await doStartSession()
}

const doStartSession = async () => {
  try {
    log('Starting live trading session...', 'info')
    const response = await fetch(`${apiUrl}/start`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        routes: [{ symbol: 'BTC-USDT', exchange: 'Binance Perpetual Futures', timeframe: '1h', strategy: 'DefaultStrategy' }],
        data_routes: [],
        paper_mode: paperMode.value,
        config: { exchanges: { 'Binance Perpetual Futures': { balance: 10000, fee: 0.0004, type: 'futures' } } }
      })
    })

    const result = await response.json()
    if (result.status === 'success') {
      sessionActive.value = true
      log('Session started successfully', 'success')
    } else {
      log(`Failed: ${result.message}`, 'error')
    }
  } catch (e) {
    log(`Error: ${e.message}`, 'error')
  }
}

const pauseSession = async () => {
  try {
    const response = await fetch(`${apiUrl}/pause`, { method: 'POST' })
    const result = await response.json()
    if (result.status === 'success') {
      log('Trading paused', 'success')
    }
  } catch (e) {
    log(`Error: ${e.message}`, 'error')
  }
}

const resumeSession = async () => {
  try {
    const response = await fetch(`${apiUrl}/resume`, { method: 'POST' })
    const result = await response.json()
    if (result.status === 'success') {
      log('Trading resumed', 'success')
    }
  } catch (e) {
    log(`Error: ${e.message}`, 'error')
  }
}

const stopSession = async () => {
  try {
    const response = await fetch(`${apiUrl}/stop`, { method: 'POST' })
    const result = await response.json()
    if (result.status === 'success') {
      sessionActive.value = false
      log('Session stopped', 'success')
      positions.value = {}
      orders.value = {}
    }
  } catch (e) {
    log(`Error: ${e.message}`, 'error')
  }
}

const closeModal = () => {
  showRealTradingModal.value = false
}

const checkConnection = async () => {
  try {
    const response = await fetch(`${apiUrl}/status`)
    isConnected.value = response.ok
    if (isConnected.value) {
      log('Connected to server', 'success')
    }
  } catch {
    isConnected.value = false
  }
}

onMounted(() => {
  checkConnection()
})

onUnmounted(() => {
  // Cleanup
})
</script>

<style scoped>
.live-trading-main {
  display: flex;
  flex-direction: column;
  height: 100%;
  gap: 1rem;
  padding: 1rem;
  background: linear-gradient(135deg, #1f2937 0%, #111827 100%);
  color: #f3f4f6;
  font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
}

.lt-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 1rem 1.5rem;
  background: #1f2937;
  border-radius: 8px;
  border: 1px solid #374151;
}

.lt-header-left {
  display: flex;
  align-items: center;
  gap: 1rem;
}

.lt-title {
  font-size: 1.5rem;
  font-weight: 700;
  background: linear-gradient(45deg, #3b82f6, #10b981);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}

.lt-status {
  font-size: 0.9rem;
  font-weight: 500;
}

.lt-status.connected {
  color: #10b981;
}

.lt-status.disconnected {
  color: #ef4444;
}

.lt-mode {
  padding: 0.5rem 1rem;
  border-radius: 20px;
  border: 1px solid #374151;
  font-size: 0.85rem;
  background: #374151;
}

.lt-mode.paper {
  border-color: #3b82f6;
}

.lt-mode.real {
  border-color: #ef4444;
  background: rgba(239, 68, 68, 0.1);
}

.lt-grid {
  display: grid;
  grid-template-columns: 300px 1fr 250px;
  gap: 1rem;
  flex: 1;
  overflow: hidden;
}

.lt-left-panel,
.lt-center-panel,
.lt-right-panel {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  overflow-y: auto;
}

.lt-card {
  background: #1f2937;
  border: 1px solid #374151;
  border-radius: 8px;
  padding: 1.5rem;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.2);
}

.lt-card h2 {
  font-size: 1rem;
  margin-bottom: 1rem;
  color: #f3f4f6;
}

.lt-form-group {
  margin-bottom: 1rem;
}

.lt-form-group label {
  display: block;
  font-size: 0.9rem;
  margin-bottom: 0.5rem;
  color: #d1d5db;
}

.lt-select {
  width: 100%;
  padding: 0.75rem;
  background: #374151;
  border: 1px solid #4b5563;
  border-radius: 6px;
  color: #f3f4f6;
  cursor: pointer;
}

.lt-button-group {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.5rem;
}

.lt-btn {
  padding: 0.75rem 1rem;
  border: none;
  border-radius: 6px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.3s ease;
  font-size: 0.9rem;
}

.lt-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.lt-btn-success { background: #10b981; color: white; }
.lt-btn-danger { background: #ef4444; color: white; }
.lt-btn-warning { background: #f59e0b; color: white; }
.lt-btn-info { background: #3b82f6; color: white; }
.lt-btn-secondary { background: #374151; color: #f3f4f6; border: 1px solid #4b5563; }

.lt-btn:hover:not(:disabled) {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
}

.lt-stats {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.lt-stat-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.75rem;
  background: #374151;
  border-radius: 6px;
  font-size: 0.9rem;
}

.lt-stat-value {
  font-weight: 700;
  font-size: 1.1rem;
}

.lt-stat-value.positive {
  color: #10b981;
}

.lt-stat-value.negative {
  color: #ef4444;
}

.lt-empty {
  text-align: center;
  color: #d1d5db;
  padding: 2rem;
}

.lt-positions-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 1rem;
}

.lt-position-card {
  background: #374151;
  border: 1px solid #4b5563;
  border-left: 4px solid #10b981;
  border-radius: 6px;
  padding: 1rem;
}

.lt-position-header {
  display: flex;
  justify-content: space-between;
  margin-bottom: 0.75rem;
}

.lt-symbol {
  font-weight: 700;
}

.lt-position-type {
  font-size: 0.75rem;
  background: #3b82f6;
  padding: 0.25rem 0.5rem;
  border-radius: 4px;
}

.lt-position-detail {
  display: flex;
  justify-content: space-between;
  font-size: 0.9rem;
  margin-bottom: 0.5rem;
}

.lt-position-detail span:first-child {
  color: #d1d5db;
}

.lt-position-pnl {
  display: flex;
  justify-content: space-between;
  margin-top: 0.75rem;
  padding-top: 0.75rem;
  border-top: 1px solid #4b5563;
  font-weight: 700;
}

.lt-position-pnl .positive {
  color: #10b981;
}

.lt-position-pnl .negative {
  color: #ef4444;
}

.lt-orders-table,
.lt-history-table {
  display: flex;
  flex-direction: column;
}

.lt-table-header {
  display: grid;
  grid-template-columns: repeat(6, 1fr);
  gap: 0.5rem;
  padding: 0.75rem;
  background: #374151;
  border-radius: 4px 4px 0 0;
  font-weight: 600;
  font-size: 0.85rem;
  border-bottom: 1px solid #4b5563;
}

.lt-table-row {
  display: grid;
  grid-template-columns: repeat(6, 1fr);
  gap: 0.5rem;
  padding: 0.75rem;
  border-bottom: 1px solid #4b5563;
  font-size: 0.9rem;
  align-items: center;
}

.lt-table-row:hover {
  background: #374151;
}

.lt-status-badge {
  display: inline-block;
  padding: 0.25rem 0.5rem;
  border-radius: 4px;
  font-size: 0.8rem;
  font-weight: 600;
}

.status-pending {
  background: #f59e0b;
  color: white;
}

.status-executed {
  background: #10b981;
  color: white;
}

.status-cancelled {
  background: #374151;
  color: #d1d5db;
}

.lt-log-card {
  display: flex;
  flex-direction: column;
  max-height: 100%;
}

.lt-log-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 1rem;
}

.lt-log-header h2 {
  margin: 0;
}

.lt-btn-small {
  padding: 0.4rem 0.8rem;
  font-size: 0.8rem;
  background: #374151;
  border: 1px solid #4b5563;
  border-radius: 4px;
  color: #f3f4f6;
  cursor: pointer;
}

.lt-log-content {
  flex: 1;
  overflow-y: auto;
  font-family: 'Courier New', monospace;
  font-size: 0.8rem;
  line-height: 1.4;
}

.lt-log-entry {
  margin-bottom: 0.25rem;
  padding-left: 0.5rem;
  border-left: 3px solid transparent;
}

.log-info { color: #d1d5db; border-left-color: #3b82f6; }
.log-success { color: #10b981; border-left-color: #10b981; }
.log-error { color: #ef4444; border-left-color: #ef4444; }
.log-warning { color: #f59e0b; border-left-color: #f59e0b; }

.lt-modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.7);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 100;
}

.lt-modal {
  background: #1f2937;
  border: 1px solid #374151;
  border-radius: 12px;
  padding: 2rem;
  max-width: 500px;
  box-shadow: 0 10px 40px rgba(0, 0, 0, 0.5);
}

.lt-modal h2 {
  margin-bottom: 1rem;
  font-size: 1.3rem;
}

.lt-warning-list {
  background: #374151;
  padding: 1rem;
  border-radius: 6px;
  margin: 1rem 0;
  border-left: 4px solid #ef4444;
}

.lt-warning-list p {
  margin: 0.5rem 0;
}

.lt-modal-buttons {
  display: flex;
  gap: 1rem;
  margin-top: 1.5rem;
}

.lt-modal-buttons .lt-btn {
  flex: 1;
}

.positive { color: #10b981; }
.negative { color: #ef4444; }

@media (max-width: 1200px) {
  .lt-grid {
    grid-template-columns: 1fr;
  }

  .lt-button-group {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 768px) {
  .lt-header {
    flex-direction: column;
    gap: 1rem;
  }

  .lt-grid {
    grid-template-columns: 1fr;
  }
}
</style>
