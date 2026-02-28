/**
 * Nezuko Live Trading Widget — Embedded in Dashboard
 * Injects "Paper Trade" button and manages the live trading UI.
 */
(function () {
    'use strict';

    // ============================
    // State
    // ============================
    let modalOpen = false;
    let authToken = '';
    let strategies = [];
    let ws = null;
    let isRunning = false;
    let liveStats = { pnl: 0, positions: [], orders: 0, time: 0 };

    // ============================
    // Styles
    // ============================
    function injectStyles() {
        if (document.getElementById('nz-live-css')) return;
        const s = document.createElement('style');
        s.id = 'nz-live-css';
        s.textContent = `
/* Reusing some classes from upload-widget, adding specific ones */
.nz-live-stat-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-bottom: 20px; }
.nz-live-card { background: #1e2230; padding: 15px; border-radius: 8px; border: 1px solid #2a2e3d; text-align: center; }
.nz-live-val { font-size: 18px; font-weight: 700; color: #e8eaf0; margin-bottom: 4px; }
.nz-live-lbl { font-size: 10px; color: #8b8fa3; text-transform: uppercase; letter-spacing: 0.05em; }
.nz-pos-table { width: 100%; border-collapse: collapse; font-size: 11px; }
.nz-pos-table th { text-align: left; color: #8b8fa3; padding: 6px; border-bottom: 1px solid #2a2e3d; font-weight: 600; }
.nz-pos-table td { padding: 8px 6px; border-bottom: 1px solid rgba(42,46,61,0.5); color: #e8eaf0; }
.nz-pos-pnl.pos { color: #34d399; }
.nz-pos-pnl.neg { color: #f87171; }
.nz-live-log { background: #0f1117; padding: 10px; border-radius: 6px; height: 150px; overflow-y: auto; font-family: monospace; font-size: 10px; color: #8b8fa3; border: 1px solid #2a2e3d; margin-top: 15px; }
.nz-badge-live { background: rgba(239, 68, 68, 0.15); color: #ef4444; border: 1px solid rgba(239, 68, 68, 0.3); padding: 2px 6px; border-radius: 4px; font-size: 9px; font-weight: 700; text-transform: uppercase; animation: pulse 2s infinite; }
.nz-badge-paper { background: rgba(99, 102, 241, 0.15); color: #6366f1; border: 1px solid rgba(99, 102, 241, 0.3); padding: 2px 6px; border-radius: 4px; font-size: 9px; font-weight: 700; text-transform: uppercase; }
@keyframes pulse { 0% { opacity: 1; } 50% { opacity: 0.6; } 100% { opacity: 1; } }
`;
        document.head.appendChild(s);
    }

    // ============================
    // HTML Components
    // ============================
    function buildModal() {
        return `
<div class="nz-ov" id="nzLiveOv">
 <div class="nz-mod" onclick="event.stopPropagation()">
  <div class="nz-mh">
   <h2>
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>
    <span class="gt">Paper Trading (Fai Binance)</span>
    <span id="nzLiveBadge" class="nz-badge-paper" style="margin-left:8px;display:none">ACTIVE</span>
   </h2>
   <button class="nz-mx" onclick="window._nzL.close()"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 6L6 18M6 6l12 12"/></svg></button>
  </div>
  
  <div class="nz-mb">
   <!-- Config View -->
   <div id="nzLiveCfg">
    <div class="nz-fg">
     <div class="nz-ff"><label>Exchange</label>
      <select id="nzL_Ex" disabled><option>Binance Futures</option></select>
     </div>
     <div class="nz-ff"><label>Symbol</label><input type="text" id="nzL_Sym" value="BTC-USDT"></div>
     <div class="nz-ff"><label>Timeframe</label>
      <select id="nzL_Tf">
       <option value="1m" selected>1 Minute</option>
       <option value="5m">5 Minutes</option>
       <option value="15m">15 Minutes</option>
       <option value="1h">1 Hour</option>
      </select>
     </div>
    </div>
    <div class="nz-fg">
     <div class="nz-ff" style="grid-column: span 2"><label>Strategy</label>
      <select id="nzL_Strat"><option>Loading...</option></select>
     </div>
     <div class="nz-ff"><label>Start Balance</label><input type="text" id="nzL_Bal" value="10000"></div>
    </div>
    
    <div style="margin-bottom:15px;display:flex;align-items:center;gap:8px">
      <input type="checkbox" id="nzL_Mock" style="width:14px;height:14px;accent-color:#6366f1">
      <label for="nzL_Mock" style="font-size:11px;color:#8b8fa3;cursor:pointer">Use Mock Data (Network Offline)</label>
    </div>
    
    <div class="nz-err" id="nzLErr" style="display:none">
     <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><path d="M15 9l-6 6M9 9l6 6"/></svg>
     <span id="nzLErrMsg"></span>
    </div>

    <div class="nz-bg">
     <button class="nz-btn nz-btn-p" onclick="window._nzL.start()">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="5 3 19 12 5 21 5 3"/></svg>
      Start Paper Trading
     </button>
    </div>
   </div>

   <!-- Dashboard View -->
   <div id="nzLiveDash" style="display:none">
    <div class="nz-live-stat-grid">
     <div class="nz-live-card">
       <div class="nz-live-val" id="nzD_Pnl" style="color:#e8eaf0">0.00%</div>
       <div class="nz-live-lbl">Unrealized PnL</div>
     </div>
     <div class="nz-live-card">
       <div class="nz-live-val" id="nzD_Bal">$10,000</div>
       <div class="nz-live-lbl">Balance</div>
     </div>
     <div class="nz-live-card">
       <div class="nz-live-val" id="nzD_Pos">0</div>
       <div class="nz-live-lbl">Open Positions</div>
     </div>
     <div class="nz-live-card">
       <div class="nz-live-val" id="nzD_Ord">0</div>
       <div class="nz-live-lbl">Active Orders</div>
     </div>
    </div>

    <div style="margin-bottom:8px;font-size:12px;font-weight:600;color:#e8eaf0">Open Positions</div>
    <div style="border:1px solid #2a2e3d;border-radius:6px;overflow:hidden;margin-bottom:15px">
     <table class="nz-pos-table">
      <thead><tr><th>Symbol</th><th>Side</th><th>Size</th><th>Entry</th><th>Current</th><th>PnL</th></tr></thead>
      <tbody id="nzD_PosBody"><tr><td colspan="6" style="text-align:center;padding:15px;color:#5a5e72">No open positions</td></tr></tbody>
     </table>
    </div>

    <div class="nz-bg" style="justify-content:space-between">
     <div style="font-size:10px;color:#5a5e72;display:flex;align-items:center;gap:6px">
       <div style="width:6px;height:6px;background:#34d399;border-radius:50%;animation:pulse 1s infinite"></div>
       Live System Active
     </div>
     <button class="nz-btn nz-btn-g" style="color:#f87171;border-color:rgba(248,113,113,0.3)" onclick="window._nzL.stop()">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="6" y="4" width="4" height="16"/><rect x="14" y="4" width="4" height="16"/></svg>
      Stop Session
     </button>
    </div>
   </div>

  </div>
 </div>
</div>`;
    }

    function makeBtn() {
        const d = document.createElement('div');
        d.className = 'nz-up-btn';
        d.id = 'nzLiveBtn';
        d.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
      <polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>
      <div class="nz-tip">Paper Trade</div>`;
        d.addEventListener('click', () => window._nzL.open());
        return d;
    }

    // ============================
    // Logic
    // ============================
    async function getStrategies() {
        try {
            const r = await fetch('/strategy/all', {
                headers: { 'Authorization': authToken }
            });
            const data = await r.json();
            if (Array.isArray(data)) {
                strategies = data;
                const sel = document.getElementById('nzL_Strat');
                sel.innerHTML = strategies.map(s => `<option value="${s}">${s}</option>`).join('');
            }
        } catch (e) {
            console.error('Failed to fetch strategies', e);
        }
    }

    async function checkStatus() {
        try {
            const r = await fetch('/live/status');
            const d = await r.json();
            isRunning = d.is_running;
            if (isRunning) {
                showView('dashboard');
                connectWs();
            } else {
                showView('config');
            }
        } catch (e) { }
    }

    async function startSession() {
        const strat = document.getElementById('nzL_Strat').value;
        const sym = document.getElementById('nzL_Sym').value.trim();
        const bal = parseFloat(document.getElementById('nzL_Bal').value) || 10000;
        const tf = document.getElementById('nzL_Tf').value;
        const useMock = document.getElementById('nzL_Mock').checked;

        if (!strat || strat === 'Loading...') return showErr('Please select a strategy');
        if (!sym) return showErr('Please enter a symbol');

        try {
            const payload = {
                routes: [{ exchange: 'Binance Futures', symbol: sym, timeframe: tf, strategy: strat }],
                paper_mode: true,
                config: {
                    exchanges: { 'Binance Futures': { balance: bal, fee: 0.0004 } },
                    env: { use_mock_data: useMock }
                }
            };

            const r = await fetch('/live/start', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json', 'Authorization': authToken },
                body: JSON.stringify(payload)
            });
            const d = await r.json();
            if (d.status === 'success') {
                isRunning = true;
                showView('dashboard');
                connectWs();
            } else {
                showErr(d.message);
            }
        } catch (e) {
            showErr(e.message);
        }
    }

    async function stopSession() {
        try {
            const r = await fetch('/live/stop', { method: 'POST' });
            isRunning = false;
            if (ws) ws.close();
            showView('config');
        } catch (e) { }
    }

    function connectWs() {
        if (ws && ws.readyState === 1) return;

        const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
        ws = new WebSocket(`${proto}//${location.host}/ws?token=${authToken}`);

        ws.onopen = () => console.log('Live WS Connected');
        ws.onmessage = (msg) => {
            try {
                const d = JSON.parse(msg.data);
                if (d.type === 'live_status') {
                    updateDashboard(d.data);
                }
            } catch (e) { }
        };
        ws.onclose = () => {
            if (isRunning) setTimeout(connectWs, 2000);
        };
    }

    function updateDashboard(data) {
        // Update UI with data from backend
        // data = { status, positions: [], active_orders: N, ... }
        document.getElementById('nzD_Ord').textContent = data.active_orders;

        // Populate positions table
        const tbody = document.getElementById('nzD_PosBody');
        if (!data.positions || data.positions.length === 0) {
            tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;padding:15px;color:#5a5e72">No open positions</td></tr>';
            document.getElementById('nzD_Pos').textContent = '0';
            document.getElementById('nzD_Pnl').textContent = '0.00%';
            return;
        }

        document.getElementById('nzD_Pos').textContent = data.positions.length;

        let html = '';
        let totalPnl = 0;
        data.positions.forEach(p => {
            // Basic PnL estimate (should ideally come from backend)
            const pnl = p.pnl || 0;
            const pnlClass = pnl >= 0 ? 'pos' : 'neg';
            totalPnl += pnl;

            html += `<tr>
             <td>${p.symbol}</td>
             <td style="color:${p.qty > 0 ? '#34d399' : '#f87171'}">${p.qty > 0 ? 'LONG' : 'SHORT'}</td>
             <td>${Math.abs(p.qty)}</td>
             <td>${p.entry_price.toFixed(2)}</td>
             <td>${p.current_price.toFixed(2)}</td>
             <td class="nz-pos-pnl ${pnlClass}">${pnl.toFixed(2)}%</td>
           </tr>`;
        });
        tbody.innerHTML = html;

        const pnlTxt = document.getElementById('nzD_Pnl');
        pnlTxt.textContent = totalPnl.toFixed(2) + '%';
        pnlTxt.style.color = totalPnl >= 0 ? '#34d399' : '#f87171';
    }

    // ============================
    // Helpers
    // ============================
    function showView(view) {
        document.getElementById('nzLiveCfg').style.display = view === 'config' ? '' : 'none';
        document.getElementById('nzLiveDash').style.display = view === 'dashboard' ? '' : 'none';
        document.getElementById('nzLiveBadge').style.display = view === 'dashboard' ? '' : 'none';
    }

    function showErr(msg) {
        document.getElementById('nzLErrMsg').textContent = msg;
        document.getElementById('nzLErr').style.display = 'flex';
        setTimeout(() => document.getElementById('nzLErr').style.display = 'none', 5000);
    }

    function getAuth() {
        if (authToken) return authToken;
        for (const c of document.cookie.split(';')) {
            const [k, v] = c.trim().split('=');
            if (k === 'auth_token' || k === 'token') { authToken = v; return v; }
        }
        const t = localStorage.getItem('auth_token') || localStorage.getItem('token');
        if (t) { authToken = t; return t; }
        return null;
    }

    // ============================
    // Init / Injection
    // ============================
    function inject() {
        if (document.getElementById('nzLiveBtn')) return;

        // Inject next to Upload button (which injects next to Benchmark)
        const uploadBtn = document.getElementById('nzUploadBtn');
        if (uploadBtn && uploadBtn.parentElement) {
            const btn = makeBtn();
            uploadBtn.parentElement.insertBefore(btn, uploadBtn.nextSibling);
            return;
        }
    }

    function init() {
        injectStyles();

        // Build modal once
        if (!document.getElementById('nzLiveOv')) {
            const d = document.createElement('div');
            d.innerHTML = buildModal();
            document.body.appendChild(d.firstElementChild);

            document.getElementById('nzLiveOv').addEventListener('click', (e) => {
                if (e.target.id === 'nzLiveOv') window._nzL.close();
            });
        }

        // Watch for injection spot
        setInterval(inject, 500);

        getAuth();
        checkStatus();
    }

    window._nzL = {
        open() {
            document.getElementById('nzLiveOv').classList.add('open');
            modalOpen = true;
            getStrategies();
            getAuth();
            checkStatus(); // Update state on open
        },
        close() {
            document.getElementById('nzLiveOv').classList.remove('open');
            modalOpen = false;
        },
        start: startSession,
        stop: stopSession
    };

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
    else init();

})();
