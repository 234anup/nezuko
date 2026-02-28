/**
 * Live Trading Dashboard JavaScript
 * Manages WebSocket connections, API calls, and UI updates
 */

class LiveTradingDashboard {
    constructor() {
        this.ws = null;
        this.baseUrl = window.location.origin;
        this.apiUrl = `${this.baseUrl}/live`;
        this.wsUrl = `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/ws`;
        this.isConnected = false;
        this.sessionActive = false;
        this.paperMode = true;
        this.trades = [];
        this.positions = {};
        this.orders = {};
        this.tradeHistory = [];

        this.initializeElements();
        this.attachEventListeners();
        this.checkConnection();
    }

    initializeElements() {
        // Control buttons
        this.startBtn = document.getElementById('startBtn');
        this.pauseBtn = document.getElementById('pauseBtn');
        this.resumeBtn = document.getElementById('resumeBtn');
        this.stopBtn = document.getElementById('stopBtn');

        // Mode selector
        this.modeSelect = document.getElementById('modeSelect');

        // Status indicators
        this.connectionStatus = document.getElementById('connectionStatus');
        this.tradingModeIndicator = document.getElementById('tradingMode');

        // Containers
        this.positionsContainer = document.getElementById('positionsContainer');
        this.ordersContainer = document.getElementById('ordersContainer');
        this.historyContainer = document.getElementById('historyContainer');
        this.marketDataContainer = document.getElementById('marketDataContainer');
        this.logContainer = document.getElementById('logContainer');

        // Stats
        this.totalTradesEl = document.getElementById('totalTrades');
        this.winRateEl = document.getElementById('winRate');
        this.totalPnLEl = document.getElementById('totalPnL');
        this.totalFeesEl = document.getElementById('totalFees');

        // Modal
        this.realTradingModal = document.getElementById('realTradingModal');
        this.confirmRealTradingBtn = document.getElementById('confirmRealTrading');
        this.cancelRealTradingBtn = document.getElementById('cancelRealTrading');

        // Other
        this.clearLogsBtn = document.getElementById('clearLogs');
    }

    attachEventListeners() {
        this.startBtn.addEventListener('click', () => this.handleStart());
        this.pauseBtn.addEventListener('click', () => this.handlePause());
        this.resumeBtn.addEventListener('click', () => this.handleResume());
        this.stopBtn.addEventListener('click', () => this.handleStop());
        this.clearLogsBtn.addEventListener('click', () => this.clearLogs());

        this.modeSelect.addEventListener('change', (e) => {
            this.paperMode = e.target.value === 'paper';
            this.updateModeIndicator();
        });

        this.confirmRealTradingBtn.addEventListener('click', () => this.proceedWithRealTrading());
        this.cancelRealTradingBtn.addEventListener('click', () => this.closeModal());
    }

    async checkConnection() {
        try {
            const response = await fetch(`${this.apiUrl}/status`);
            if (response.ok) {
                this.setConnected(true);
                await this.loadSessionStatus();
            }
        } catch (e) {
            this.setConnected(false);
            this.log('Failed to connect to server', 'error');
            setTimeout(() => this.checkConnection(), 3000);
        }
    }

    setConnected(connected) {
        this.isConnected = connected;
        if (connected) {
            this.connectionStatus.textContent = '● Connected';
            this.connectionStatus.className = 'status-indicator connected';
            this.initializeWebSocket();
        } else {
            this.connectionStatus.textContent = '● Disconnected';
            this.connectionStatus.className = 'status-indicator disconnected';
            if (this.ws) {
                this.ws.close();
            }
        }
    }

    initializeWebSocket() {
        try {
            this.ws = new WebSocket(this.wsUrl);

            this.ws.onopen = () => {
                this.log('WebSocket connection established', 'success');
            };

            this.ws.onmessage = (event) => {
                try {
                    const data = JSON.parse(event.data);
                    this.handleWebSocketMessage(data);
                } catch (e) {
                    this.log(`Failed to parse WebSocket message: ${e.message}`, 'error');
                }
            };

            this.ws.onerror = (error) => {
                this.log(`WebSocket error: ${error}`, 'error');
            };

            this.ws.onclose = () => {
                this.log('WebSocket disconnected', 'warning');
                setTimeout(() => this.initializeWebSocket(), 3000);
            };
        } catch (e) {
            this.log(`Failed to initialize WebSocket: ${e.message}`, 'error');
        }
    }

    handleWebSocketMessage(data) {
        switch (data.type) {
            case 'live_status':
                this.updateLiveStatus(data.data);
                break;
            case 'order_update':
                this.updateOrder(data.data);
                break;
            case 'position_update':
                this.updatePosition(data.data);
                break;
            default:
                console.log('Unknown message type:', data.type);
        }
    }

    updateLiveStatus(data) {
        // Update positions
        if (data.positions) {
            this.positions = {};
            data.positions.forEach(pos => {
                this.positions[pos.symbol] = pos;
            });
            this.renderPositions();
        }

        // Update statistics
        if (data.stats) {
            this.updateStats(data.stats);
        }

        // Update trading status
        if (data.status) {
            if (data.status === 'started') {
                this.sessionActive = true;
                this.updateButtonStates();
            } else if (data.status === 'stopped') {
                this.sessionActive = false;
                this.updateButtonStates();
            }
        }

        // Log any updates
        if (data.status) {
            this.log(`Session ${data.status}`, 'info');
        }
    }

    updateStats(stats) {
        this.totalTradesEl.textContent = stats.total_trades || 0;
        
        const winRate = stats.total_trades > 0 
            ? ((stats.winning_trades / stats.total_trades) * 100).toFixed(1)
            : 0;
        this.winRateEl.textContent = `${winRate}%`;

        const pnlValue = parseFloat(stats.total_pnl || 0).toFixed(2);
        this.totalPnLEl.textContent = `$${pnlValue}`;
        this.totalPnLEl.className = `stat-value ${parseFloat(pnlValue) >= 0 ? 'positive' : 'negative'}`;

        this.totalFeesEl.textContent = `$${parseFloat(stats.total_fees || 0).toFixed(2)}`;
    }

    updateOrder(orderData) {
        this.orders[orderData.id] = orderData;
        this.renderOrders();
        
        if (orderData.status === 'EXECUTED') {
            this.log(`Order filled: ${orderData.side.toUpperCase()} ${orderData.qty} ${orderData.symbol} @ ${orderData.price.toFixed(2)}`, 'success');
            this.tradeHistory.unshift({
                ...orderData,
                filledAt: new Date()
            });
            this.renderTradeHistory();
        }
    }

    updatePosition(posData) {
        this.positions[posData.symbol] = posData;
        this.renderPositions();
        this.log(`Position updated: ${posData.symbol} (${posData.qty} @ ${posData.entry_price.toFixed(2)})`, 'info');
    }

    async loadSessionStatus() {
        try {
            const response = await fetch(`${this.apiUrl}/status`);
            const result = await response.json();

            if (result.data && result.data.is_running) {
                this.sessionActive = true;
                if (result.data.state) {
                    this.paperMode = result.data.state.paper_mode;
                    this.modeSelect.value = this.paperMode ? 'paper' : 'real';
                }
            }
            
            this.updateButtonStates();
        } catch (e) {
            console.error('Failed to load session status:', e);
        }
    }

    async handleStart() {
        // Check if real trading mode selected
        if (!this.paperMode) {
            this.openModal();
            return;
        }

        await this.startSession();
    }

    openModal() {
        this.realTradingModal.style.display = 'flex';
    }

    closeModal() {
        this.realTradingModal.style.display = 'none';
    }

    async proceedWithRealTrading() {
        this.closeModal();
        await this.startSession();
    }

    async startSession() {
        try {
            this.log('Starting live trading session...', 'info');

            const response = await fetch(`${this.apiUrl}/start`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    routes: this.getRoutes(),
                    data_routes: [],
                    paper_mode: this.paperMode,
                    config: this.getConfig()
                })
            });

            const result = await response.json();

            if (result.status === 'success') {
                this.sessionActive = true;
                this.log('Live trading session started successfully', 'success');
                this.updateButtonStates();
            } else {
                this.log(`Failed to start session: ${result.message}`, 'error');
            }
        } catch (e) {
            this.log(`Error starting session: ${e.message}`, 'error');
        }
    }

    async handlePause() {
        try {
            this.log('Pausing live trading...', 'warning');
            const response = await fetch(`${this.apiUrl}/pause`, { method: 'POST' });
            const result = await response.json();

            if (result.status === 'success') {
                this.log('Trading paused', 'success');
                this.pauseBtn.disabled = true;
                this.resumeBtn.disabled = false;
            }
        } catch (e) {
            this.log(`Error pausing session: ${e.message}`, 'error');
        }
    }

    async handleResume() {
        try {
            this.log('Resuming live trading...', 'info');
            const response = await fetch(`${this.apiUrl}/resume`, { method: 'POST' });
            const result = await response.json();

            if (result.status === 'success') {
                this.log('Trading resumed', 'success');
                this.resumeBtn.disabled = true;
                this.pauseBtn.disabled = false;
            }
        } catch (e) {
            this.log(`Error resuming session: ${e.message}`, 'error');
        }
    }

    async handleStop() {
        try {
            this.log('Stopping live trading session...', 'warning');
            const response = await fetch(`${this.apiUrl}/stop`, { method: 'POST' });
            const result = await response.json();

            if (result.status === 'success') {
                this.sessionActive = false;
                this.log('Live trading session stopped', 'success');
                this.updateButtonStates();
                this.positions = {};
                this.orders = {};
                this.renderPositions();
                this.renderOrders();
            }
        } catch (e) {
            this.log(`Error stopping session: ${e.message}`, 'error');
        }
    }

    updateButtonStates() {
        if (this.sessionActive) {
            this.startBtn.disabled = true;
            this.pauseBtn.disabled = false;
            this.resumeBtn.disabled = true;
            this.stopBtn.disabled = false;
        } else {
            this.startBtn.disabled = false;
            this.pauseBtn.disabled = true;
            this.resumeBtn.disabled = true;
            this.stopBtn.disabled = true;
        }
    }

    updateModeIndicator() {
        const modeText = this.paperMode ? 'Paper Mode' : 'Real Trading';
        this.tradingModeIndicator.textContent = modeText;
        this.tradingModeIndicator.style.background = this.paperMode ? 'var(--lighter-bg)' : 'var(--danger-color)';
    }

    renderPositions() {
        const positions = Object.values(this.positions);

        if (positions.length === 0) {
            this.positionsContainer.innerHTML = '<p class="empty-state">No open positions</p>';
            return;
        }

        this.positionsContainer.innerHTML = positions.map(pos => `
            <div class="position-card">
                <div class="position-header">
                    <span class="position-symbol">${pos.symbol}</span>
                    <span class="position-type">${pos.type.toUpperCase()}</span>
                </div>
                <div class="position-row">
                    <span class="position-label">Size</span>
                    <span class="position-value">${parseFloat(pos.qty).toFixed(4)}</span>
                </div>
                <div class="position-row">
                    <span class="position-label">Entry</span>
                    <span class="position-value">$${parseFloat(pos.entry_price).toFixed(2)}</span>
                </div>
                <div class="position-row">
                    <span class="position-label">Current</span>
                    <span class="position-value">$${parseFloat(pos.current_price).toFixed(2)}</span>
                </div>
                <div class="position-pnl">
                    <span class="pnl-label">PnL</span>
                    <span class="pnl-value ${parseFloat(pos.pnl) >= 0 ? 'positive' : 'negative'}">
                        $${parseFloat(pos.pnl).toFixed(2)}
                    </span>
                </div>
            </div>
        `).join('');
    }

    renderOrders() {
        const orders = Object.values(this.orders);

        if (orders.length === 0) {
            this.ordersContainer.innerHTML = '<p class="empty-state">No active orders</p>';
            return;
        }

        const tableHTML = `
            <table class="table">
                <thead>
                    <tr>
                        <th>Symbol</th>
                        <th>Side</th>
                        <th>Type</th>
                        <th>Qty</th>
                        <th>Price</th>
                        <th>Status</th>
                    </tr>
                </thead>
                <tbody>
                    ${orders.map(order => `
                        <tr>
                            <td><strong>${order.symbol}</strong></td>
                            <td>${order.side.toUpperCase()}</td>
                            <td>${order.type}</td>
                            <td>${parseFloat(order.qty).toFixed(4)}</td>
                            <td>$${parseFloat(order.price).toFixed(2)}</td>
                            <td><span class="order-status status-${order.status.toLowerCase()}">${order.status}</span></td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        `;

        this.ordersContainer.innerHTML = tableHTML;
    }

    renderTradeHistory() {
        if (this.tradeHistory.length === 0) {
            this.historyContainer.innerHTML = '<p class="empty-state">No trade history</p>';
            return;
        }

        const tableHTML = `
            <table class="table">
                <thead>
                    <tr>
                        <th>Time</th>
                        <th>Symbol</th>
                        <th>Side</th>
                        <th>Qty</th>
                        <th>Price</th>
                        <th>PnL</th>
                    </tr>
                </thead>
                <tbody>
                    ${this.tradeHistory.slice(0, 20).map(trade => `
                        <tr>
                            <td>${new Date(trade.filledAt).toLocaleTimeString()}</td>
                            <td><strong>${trade.symbol}</strong></td>
                            <td>${trade.side.toUpperCase()}</td>
                            <td>${parseFloat(trade.qty).toFixed(4)}</td>
                            <td>$${parseFloat(trade.price).toFixed(2)}</td>
                            <td><span class="${trade.pnl >= 0 ? 'positive' : 'negative'}">$${parseFloat(trade.pnl || 0).toFixed(2)}</span></td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        `;

        this.historyContainer.innerHTML = tableHTML;
    }

    log(message, type = 'info') {
        const timestamp = new Date().toLocaleTimeString();
        const logEntry = document.createElement('div');
        logEntry.className = `log-entry log-${type}`;
        logEntry.textContent = `[${timestamp}] ${message}`;

        this.logContainer.appendChild(logEntry);
        this.logContainer.scrollTop = this.logContainer.scrollHeight;

        // Keep only last 100 logs
        while (this.logContainer.children.length > 100) {
            this.logContainer.removeChild(this.logContainer.firstChild);
        }
    }

    clearLogs() {
        this.logContainer.innerHTML = '';
    }

    getRoutes() {
        // Return sample routes - in real implementation, these would be user-provided
        return [
            {
                symbol: 'BTC-USDT',
                exchange: 'Binance Perpetual Futures',
                timeframe: '1h',
                strategy: 'DefaultStrategy'
            }
        ];
    }

    getConfig() {
        return {
            exchanges: {
                'Binance Perpetual Futures': {
                    balance: 10000,
                    fee: 0.0004,
                    type: 'futures'
                }
            }
        };
    }
}

// Initialize dashboard when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.dashboard = new LiveTradingDashboard();
});
