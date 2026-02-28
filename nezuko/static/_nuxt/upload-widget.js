/**
 * Nezuko Upload Widget — Embedded in Backtest Dashboard
 * Injects an "Upload Data" button right next to the Benchmark button
 * and integrates with Import Candles after successful upload.
 */
(function () {
  'use strict';

  // ============================
  // State
  // ============================
  let modalOpen = false;
  let csvContent = '';
  let authToken = '';
  let parsedRows = [];
  let parsedHeaders = [];
  let fileName = '';

  // ============================
  // Styles
  // ============================
  function injectStyles() {
    if (document.getElementById('nz-upload-css')) return;
    const s = document.createElement('style');
    s.id = 'nz-upload-css';
    s.textContent = `
/* ── Upload Toolbar Button ── */
.nz-up-btn{display:inline-flex;align-items:center;justify-content:center;width:32px;height:32px;
  border-radius:6px;color:rgb(156,163,175);cursor:pointer;transition:all .2s;position:relative;flex-shrink:0}
.nz-up-btn:hover{color:#e5e7eb;background:rgba(107,114,128,.12)}
.nz-up-btn svg{width:18px;height:18px}
.nz-up-btn .nz-tip{display:none;position:absolute;bottom:-30px;left:50%;transform:translateX(-50%);
  background:#1f2937;color:#e5e7eb;font-size:10px;font-weight:600;padding:3px 8px;border-radius:5px;
  white-space:nowrap;border:1px solid #374151;box-shadow:0 4px 12px rgba(0,0,0,.3);z-index:200;pointer-events:none}
.nz-up-btn .nz-tip::before{content:'';position:absolute;top:-4px;left:50%;transform:translateX(-50%);
  border-width:0 4px 4px 4px;border-style:solid;border-color:transparent transparent #374151 transparent}
.nz-up-btn:hover .nz-tip{display:block}

/* ── Modal Overlay ── */
.nz-ov{position:fixed;inset:0;background:rgba(0,0,0,.55);backdrop-filter:blur(4px);z-index:9999;
  display:flex;align-items:center;justify-content:center;opacity:0;transition:opacity .2s;pointer-events:none}
.nz-ov.open{opacity:1;pointer-events:auto}

/* ── Modal ── */
.nz-mod{background:#161920;border:1px solid #2a2e3d;border-radius:14px;width:660px;max-width:94vw;
  max-height:86vh;overflow-y:auto;box-shadow:0 20px 56px rgba(0,0,0,.5);
  transform:translateY(10px) scale(.98);transition:transform .2s}
.nz-ov.open .nz-mod{transform:translateY(0) scale(1)}

/* Header */
.nz-mh{display:flex;align-items:center;justify-content:space-between;padding:14px 18px;border-bottom:1px solid #2a2e3d}
.nz-mh h2{font-size:14px;font-weight:700;color:#e8eaf0;display:flex;align-items:center;gap:7px}
.nz-mh h2 .gt{background:linear-gradient(135deg,#6366f1,#a855f7);-webkit-background-clip:text;
  background-clip:text;-webkit-text-fill-color:transparent}
.nz-mx{width:26px;height:26px;display:flex;align-items:center;justify-content:center;border-radius:5px;
  border:none;background:transparent;color:#6b7280;cursor:pointer;transition:all .2s}
.nz-mx:hover{background:rgba(248,113,113,.1);color:#f87171}
.nz-mx svg{width:14px;height:14px}

/* Body */
.nz-mb{padding:18px}

/* Steps */
.nz-steps{display:flex;gap:5px;margin-bottom:14px}
.nz-st{flex:1;display:flex;align-items:center;gap:5px;padding:7px 9px;background:#1a1d27;
  border:1px solid #2a2e3d;border-radius:7px;font-size:10px;font-weight:600;color:#5a5e72;transition:all .3s}
.nz-st.on{border-color:#6366f1;background:rgba(99,102,241,.08);color:#e8eaf0}
.nz-st.ok{border-color:#34d399;background:rgba(52,211,153,.08);color:#34d399}
.nz-sn{width:18px;height:18px;border-radius:50%;display:flex;align-items:center;justify-content:center;
  font-size:9px;font-weight:700;background:#1e2230;border:1.5px solid #2a2e3d;flex-shrink:0}
.nz-st.on .nz-sn{background:#6366f1;border-color:#6366f1;color:#fff}
.nz-st.ok .nz-sn{background:#34d399;border-color:#34d399;color:#fff}

/* Drop Zone */
.nz-dz{border:2px dashed #2a2e3d;border-radius:10px;padding:32px 18px;text-align:center;
  cursor:pointer;transition:all .3s;position:relative}
.nz-dz:hover,.nz-dz.over{border-color:#6366f1;background:rgba(99,102,241,.05)}
.nz-dz input{position:absolute;inset:0;opacity:0;cursor:pointer}
.nz-dz-ic{width:44px;height:44px;margin:0 auto 8px;border-radius:50%;background:#1e2230;
  display:flex;align-items:center;justify-content:center;transition:all .3s}
.nz-dz:hover .nz-dz-ic{background:rgba(99,102,241,.12);transform:scale(1.05)}
.nz-dz-ic svg{width:20px;height:20px;color:#6366f1}
.nz-dz h3{font-size:12px;font-weight:600;color:#e8eaf0;margin-bottom:3px}
.nz-dz p{font-size:11px;color:#8b8fa3}
.nz-badges{display:flex;gap:5px;justify-content:center;margin-top:8px}
.nz-badge{font-size:8px;font-weight:700;text-transform:uppercase;padding:2px 7px;border-radius:3px;
  background:#1e2230;color:#8b8fa3;border:1px solid #2a2e3d}

/* Format Help */
.nz-fh{background:#1e2230;border-radius:7px;padding:10px;margin-top:10px}
.nz-fh h4{font-size:10px;font-weight:600;margin-bottom:5px;color:#e8eaf0}
.nz-fh code{display:block;background:#0f1117;padding:8px;border-radius:5px;font-size:10px;color:#8b8fa3;
  overflow-x:auto;line-height:1.5;font-family:'SF Mono','Menlo','Consolas',monospace}
.nz-fh .nz-ht{font-size:10px;color:#5a5e72;margin-top:5px}

/* File Bar */
.nz-fb{display:flex;align-items:center;justify-content:space-between;padding:9px 10px;
  background:#1e2230;border-radius:7px;margin-bottom:10px}
.nz-fb-l{display:flex;align-items:center;gap:8px}
.nz-fi{width:30px;height:30px;border-radius:5px;background:rgba(99,102,241,.12);
  display:flex;align-items:center;justify-content:center}
.nz-fi svg{width:14px;height:14px;color:#6366f1}
.nz-fn{font-size:12px;font-weight:600;color:#e8eaf0}
.nz-fs{font-size:10px;color:#8b8fa3}
.nz-rb{background:none;border:none;color:#5a5e72;cursor:pointer;padding:3px;border-radius:3px;
  transition:all .2s;display:flex}
.nz-rb:hover{color:#f87171;background:rgba(248,113,113,.1)}
.nz-rb svg{width:12px;height:12px}

/* Form */
.nz-fg{display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;margin-bottom:12px}
.nz-ff{display:flex;flex-direction:column;gap:3px}
.nz-ff label{font-size:9px;font-weight:600;color:#8b8fa3;text-transform:uppercase;letter-spacing:.05em}
.nz-ff select,.nz-ff input[type="text"]{background:#1e2230;border:1px solid #2a2e3d;border-radius:5px;
  padding:6px 8px;color:#e8eaf0;font-size:12px;font-family:inherit;outline:none;transition:border-color .2s}
.nz-ff select:focus,.nz-ff input:focus{border-color:#6366f1}

/* Preview */
.nz-ph{display:flex;align-items:center;justify-content:space-between;margin-bottom:4px}
.nz-ph h3{font-size:11px;font-weight:600;color:#e8eaf0}
.nz-ph span{font-size:10px;color:#5a5e72}
.nz-pi{display:flex;gap:14px;padding:4px 0;font-size:10px;color:#8b8fa3}
.nz-pi strong{color:#e8eaf0;font-weight:600}
.nz-pw{max-height:180px;overflow-y:auto;border:1px solid #2a2e3d;border-radius:5px}
.nz-pt{width:100%;border-collapse:collapse;font-size:10px}
.nz-pt th{background:#1e2230;padding:4px 7px;text-align:left;font-weight:600;font-size:9px;
  text-transform:uppercase;letter-spacing:.05em;color:#8b8fa3;border-bottom:1px solid #2a2e3d;
  position:sticky;top:0;z-index:1}
.nz-pt td{padding:3px 7px;border-bottom:1px solid rgba(42,46,61,.5);font-family:'SF Mono','Menlo',monospace;
  font-size:10px;color:#8b8fa3}
.nz-pt tr:hover td{background:#1e2230;color:#e8eaf0}

/* Buttons */
.nz-bg{display:flex;gap:7px;justify-content:flex-end;margin-top:12px}
.nz-btn{display:inline-flex;align-items:center;gap:5px;padding:6px 14px;border-radius:7px;font-size:12px;
  font-weight:600;font-family:inherit;border:none;cursor:pointer;transition:all .2s}
.nz-btn svg{width:13px;height:13px}
.nz-btn-p{background:linear-gradient(135deg,#6366f1,#a855f7);color:#fff;box-shadow:0 2px 8px rgba(99,102,241,.2)}
.nz-btn-p:hover{transform:translateY(-1px);box-shadow:0 4px 14px rgba(99,102,241,.3)}
.nz-btn-p:disabled{opacity:.5;cursor:not-allowed;transform:none;box-shadow:none}
.nz-btn-g{background:transparent;color:#8b8fa3;border:1px solid #2a2e3d}
.nz-btn-g:hover{border-color:#3a3f52;color:#e8eaf0}

/* Success */
.nz-sc{text-align:center;padding:10px 0}
.nz-si{width:52px;height:52px;border-radius:50%;background:rgba(52,211,153,.1);
  display:flex;align-items:center;justify-content:center;margin:0 auto 10px}
.nz-si svg{width:26px;height:26px;color:#34d399}
.nz-sc h3{font-size:15px;font-weight:700;color:#e8eaf0;margin-bottom:3px}
.nz-sc p{font-size:12px;color:#8b8fa3;margin-bottom:12px}
.nz-ss{display:grid;grid-template-columns:repeat(3,1fr);gap:7px;margin:12px 0}
.nz-sv{background:#1e2230;padding:10px;border-radius:7px;border:1px solid #2a2e3d}
.nz-sv-v{font-size:16px;font-weight:800;background:linear-gradient(135deg,#6366f1,#a855f7);
  -webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}
.nz-sv-l{font-size:8px;color:#5a5e72;text-transform:uppercase;letter-spacing:.05em;margin-top:1px}

/* Progress */
.nz-pc{text-align:center;padding:18px 0}
.nz-spin{width:18px;height:18px;border:2px solid rgba(99,102,241,.2);border-top-color:#6366f1;
  border-radius:50%;animation:nzspin .6s linear infinite;margin:0 auto 8px}
@keyframes nzspin{to{transform:rotate(360deg)}}
.nz-bar{width:100%;height:3px;background:#1e2230;border-radius:999px;overflow:hidden;margin-top:10px}
.nz-fill{height:100%;background:linear-gradient(90deg,#6366f1,#a855f7);border-radius:999px;
  transition:width .3s ease;width:0%}

/* Error */
.nz-err{padding:7px 9px;border-radius:5px;font-size:11px;display:flex;align-items:flex-start;gap:6px;
  background:rgba(248,113,113,.08);border:1px solid rgba(248,113,113,.15);color:#f87171;margin-bottom:8px}
.nz-err svg{width:13px;height:13px;flex-shrink:0;margin-top:1px}

/* Scrollbar */
.nz-mod::-webkit-scrollbar{width:4px}
.nz-mod::-webkit-scrollbar-track{background:transparent}
.nz-mod::-webkit-scrollbar-thumb{background:#2a2e3d;border-radius:2px}
`;
    document.head.appendChild(s);
  }

  // ============================
  // Modal HTML
  // ============================
  function buildModal() {
    return `
<div class="nz-ov" id="nzOv">
 <div class="nz-mod" onclick="event.stopPropagation()">
  <div class="nz-mh">
   <h2><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4M17 8l-5-5-5 5M12 3v12"/></svg>
   <span class="gt">Upload Historical Data</span></h2>
   <button class="nz-mx" onclick="window._nzU.close()"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 6L6 18M6 6l12 12"/></svg></button>
  </div>
  <div class="nz-mb">
   <div class="nz-steps">
    <div class="nz-st on" id="nzS1"><div class="nz-sn">1</div>Upload File</div>
    <div class="nz-st" id="nzS2"><div class="nz-sn">2</div>Configure</div>
    <div class="nz-st" id="nzS3"><div class="nz-sn">3</div>Import</div>
   </div>
   <div class="nz-err" id="nzErr" style="display:none">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><path d="M15 9l-6 6M9 9l6 6"/></svg>
    <span id="nzErrMsg"></span>
   </div>

   <!-- Upload -->
   <div id="nzSecUp">
    <div class="nz-dz" id="nzDz">
     <input type="file" id="nzFi" accept=".csv,.txt,.tsv">
     <div class="nz-dz-ic"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4M17 8l-5-5-5 5M12 3v12"/></svg></div>
     <h3>Drop your market data file here</h3>
     <p>or click to browse — CSV, TXT, TSV with OHLCV data</p>
     <div class="nz-badges"><span class="nz-badge">CSV</span><span class="nz-badge">TXT</span><span class="nz-badge">TSV</span></div>
    </div>
    <div class="nz-fh">
     <h4>📋 Expected CSV Format</h4>
     <code>timestamp,open,high,low,close,volume\n1609459200000,29000.0,29100.0,28900.0,29050.0,100.5\n1609459260000,29050.0,29150.0,28950.0,29100.0,200.3</code>
     <p class="nz-ht">Columns: timestamp (or date/time/unix), open, high, low, close, volume. Case-insensitive.</p>
    </div>
   </div>

   <!-- Config -->
   <div id="nzSecCfg" style="display:none">
    <div class="nz-fb">
     <div class="nz-fb-l">
      <div class="nz-fi"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/><polyline points="14,2 14,8 20,8"/></svg></div>
      <div><div class="nz-fn" id="nzFN">—</div><div class="nz-fs" id="nzFS">—</div></div>
     </div>
     <button class="nz-rb" onclick="window._nzU.reset()"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 6L6 18M6 6l12 12"/></svg></button>
    </div>
    <div class="nz-fg">
     <div class="nz-ff"><label>Exchange</label>
      <select id="nzEx">
       <option value="Binance Perpetual Futures">Binance Futures</option>
       <option value="Binance Spot">Binance Spot</option>
       <option value="Bybit USDT Perpetual">Bybit USDT Perp</option>
       <option value="Bybit USDC Perpetual">Bybit USDC Perp</option>
       <option value="Bybit Spot">Bybit Spot</option>
       <option value="Coinbase Spot">Coinbase Spot</option>
       <option value="Hyperliquid Perpetual">Hyperliquid</option>
       <option value="Dukascopy Forex">Dukascopy Forex</option>
       <option value="Dukascopy Commodity">Dukascopy Commodity</option>
       <option value="Yahoo Finance Forex">Yahoo Finance Forex</option>
       <option value="Yahoo Finance Commodity">Yahoo Finance Commodity</option>
       <option value="Custom Exchange">Custom</option>
      </select>
     </div>
     <div class="nz-ff"><label>Symbol</label><input type="text" id="nzSym" placeholder="BTC-USDT / EUR-USD / GOLD-USD" value="BTC-USDT"></div>
     <div class="nz-ff"><label>Timeframe</label>
      <select id="nzTf">
       <option value="1m">1 Minute</option><option value="3m">3 Minutes</option>
       <option value="5m">5 Minutes</option><option value="15m">15 Minutes</option>
       <option value="30m">30 Minutes</option><option value="1h" selected>1 Hour</option>
       <option value="4h">4 Hours</option><option value="1D">1 Day</option>
      </select>
     </div>
    </div>
    <div class="nz-ph"><h3>📊 Data Preview</h3><span id="nzRC"></span></div>
    <div class="nz-pi" id="nzPI"></div>
    <div class="nz-pw"><table class="nz-pt"><thead><tr id="nzTH"></tr></thead><tbody id="nzTB"></tbody></table></div>
    <div class="nz-bg">
     <button class="nz-btn nz-btn-g" onclick="window._nzU.reset()">Reset</button>
     <button class="nz-btn nz-btn-p" id="nzImp" onclick="window._nzU.doImport()">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4M7 10l5 5 5-5M12 15V3"/></svg>
      Import Data
     </button>
    </div>
   </div>

   <!-- Progress -->
   <div id="nzSecPr" style="display:none">
    <div class="nz-pc">
     <div class="nz-spin"></div>
     <h3 style="font-size:13px;font-weight:600;color:#e8eaf0">Importing data...</h3>
     <p style="font-size:11px;color:#8b8fa3">Processing your historical market data</p>
     <div class="nz-bar"><div class="nz-fill" id="nzPF"></div></div>
    </div>
   </div>

   <!-- Success -->
   <div id="nzSecOk" style="display:none">
    <div class="nz-sc">
     <div class="nz-si"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20 6L9 17l-5-5"/></svg></div>
     <h3>Data Imported Successfully!</h3>
     <p id="nzOkMsg">Your data is now available in Import Candles.</p>
     <div class="nz-ss" id="nzOkSt"></div>
     <div class="nz-bg" style="justify-content:center">
      <button class="nz-btn nz-btn-g" onclick="window._nzU.reset()">Upload More</button>
      <button class="nz-btn nz-btn-p" onclick="window._nzU.goImportCandles()">
       <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4M7 10l5 5 5-5M12 15V3"/></svg>
       View in Import Candles
      </button>
     </div>
    </div>
   </div>
  </div>
 </div>
</div>`;
  }

  // ============================
  // Create the toolbar button element
  // ============================
  function makeBtn() {
    const d = document.createElement('div');
    d.className = 'nz-up-btn';
    d.id = 'nzUploadBtn';
    d.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
      <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4M17 8l-5-5-5 5M12 3v12"/></svg>
      <div class="nz-tip">Upload Data</div>`;
    d.addEventListener('click', () => window._nzU.open());
    return d;
  }

  // ============================
  // INJECTION — always next to Benchmark
  // ============================
  let injected = false;

  function inject() {
    // Remove any previous injection that might be stale
    const old = document.getElementById('nzUploadBtn');
    if (old) old.remove();

    // Strategy: find the Benchmark anchor and insert after it
    const benchmarkLink = document.querySelector('a[href*="benchmark"]');
    if (benchmarkLink) {
      // The benchmark link is inside the button group container
      const container = benchmarkLink.parentElement;
      if (container) {
        const btn = makeBtn();
        // Insert right after the benchmark link
        if (benchmarkLink.nextSibling) {
          container.insertBefore(btn, benchmarkLink.nextSibling);
        } else {
          container.appendChild(btn);
        }
        injected = true;
        return;
      }
    }

    // Fallback: find div with New Tab + History + Benchmark pattern
    const navs = document.querySelectorAll('nav');
    for (const nav of navs) {
      const links = nav.querySelectorAll('a');
      for (const link of links) {
        const href = link.getAttribute('href') || '';
        if (href.includes('benchmark')) {
          const container = link.parentElement;
          if (container) {
            const btn = makeBtn();
            if (link.nextSibling) container.insertBefore(btn, link.nextSibling);
            else container.appendChild(btn);
            injected = true;
            return;
          }
        }
      }
    }
  }

  // ============================
  // Auth
  // ============================
  function getAuth() {
    if (authToken) return authToken;
    // Try cookies
    for (const c of document.cookie.split(';')) {
      const [k, v] = c.trim().split('=');
      if (k === 'auth_token' || k === 'token') { authToken = v; return v; }
    }
    // Try localStorage
    const t = localStorage.getItem('auth_token') || localStorage.getItem('token');
    if (t) { authToken = t; return t; }
    return null;
  }

  async function ensureAuth() {
    if (getAuth()) return true;
    const pw = prompt('Enter your Nezuko password:');
    if (!pw) return false;
    try {
      const r = await fetch('/auth/login', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ password: pw })
      });
      const d = await r.json();
      if (d.auth_token) { authToken = d.auth_token; localStorage.setItem('auth_token', authToken); return true; }
    } catch (e) { }
    return false;
  }

  // ============================
  // File handling
  // ============================
  function handleFile(file) {
    const ext = file.name.split('.').pop().toLowerCase();
    if (!['csv', 'txt', 'tsv'].includes(ext)) { showErr('Please upload a CSV, TXT, or TSV file.'); return; }
    fileName = file.name;
    document.getElementById('nzFN').textContent = file.name;
    document.getElementById('nzFS').textContent = fmtSize(file.size);
    const reader = new FileReader();
    reader.onload = (e) => { csvContent = e.target.result; parsePreview(csvContent); showSec('config'); };
    reader.readAsText(file);
  }

  function parsePreview(content) {
    const lines = content.trim().split('\n');
    if (lines.length < 2) { showErr('File needs a header row and data rows.'); return; }
    const first = lines[0];
    let delim = ',';
    if (first.includes('\t')) delim = '\t';
    else if (first.includes(';')) delim = ';';

    parsedHeaders = first.split(delim).map(h => h.trim().replace(/"/g, ''));
    parsedRows = [];
    for (let i = 1; i < lines.length; i++) {
      if (!lines[i].trim()) continue;
      parsedRows.push(lines[i].split(delim).map(c => c.trim().replace(/"/g, '')));
    }

    const thead = document.getElementById('nzTH');
    const tbody = document.getElementById('nzTB');
    thead.innerHTML = ''; tbody.innerHTML = '';

    parsedHeaders.forEach(h => { const th = document.createElement('th'); th.textContent = h; thead.appendChild(th); });

    parsedRows.slice(0, 12).forEach(row => {
      const tr = document.createElement('tr');
      row.forEach((cell, i) => {
        const td = document.createElement('td');
        if (i === 0 && parsedHeaders[0].toLowerCase().match(/timestamp|time|date|unix/)) {
          const ts = parseFloat(cell);
          if (ts > 1e12) td.textContent = new Date(ts).toISOString().slice(0, 19).replace('T', ' ');
          else if (ts > 1e9) td.textContent = new Date(ts * 1000).toISOString().slice(0, 19).replace('T', ' ');
          else td.textContent = cell;
        } else td.textContent = cell;
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });

    document.getElementById('nzRC').textContent = parsedRows.length.toLocaleString() + ' rows';

    if (parsedRows.length > 0) {
      const ts1 = parseFloat(parsedRows[0][0]);
      const tsN = parseFloat(parsedRows[parsedRows.length - 1][0]);
      let s = parsedRows[0][0], e = parsedRows[parsedRows.length - 1][0];
      if (ts1 > 1e12) { s = new Date(ts1).toISOString().slice(0, 10); e = new Date(tsN).toISOString().slice(0, 10); }
      else if (ts1 > 1e9) { s = new Date(ts1 * 1000).toISOString().slice(0, 10); e = new Date(tsN * 1000).toISOString().slice(0, 10); }
      document.getElementById('nzPI').innerHTML =
        `<div>Rows: <strong>${parsedRows.length.toLocaleString()}</strong></div>
         <div>Columns: <strong>${parsedHeaders.length}</strong></div>
         <div>Start: <strong>${s}</strong></div>
         <div>End: <strong>${e}</strong></div>`;
    }
    setStep(2);
  }

  async function doImport() {
    if (!csvContent) return;
    const ok = await ensureAuth();
    if (!ok) { showErr('Authentication required.'); return; }

    const exchange = document.getElementById('nzEx').value;
    const symbol = document.getElementById('nzSym').value.trim();
    const timeframe = document.getElementById('nzTf').value;
    if (!symbol) { showErr('Enter a symbol (e.g. BTC-USDT)'); return; }

    showSec('progress'); setStep(3);
    const fill = document.getElementById('nzPF');
    let prog = 0;
    const iv = setInterval(() => { prog = Math.min(prog + Math.random() * 15, 90); fill.style.width = prog + '%'; }, 300);

    try {
      const res = await fetch('/candles/upload-csv', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Authorization': authToken },
        body: JSON.stringify({ exchange, symbol, timeframe, csv_content: csvContent, on_conflict: 'replace' })
      });
      clearInterval(iv);
      fill.style.width = '100%';
      const data = await res.json();
      if (res.ok && data.success) {
        setTimeout(() => {
          showSec('success');
          document.getElementById('nzOkMsg').textContent = data.message || `Imported ${data.total_candles} candles. Data is now available in Import Candles.`;
          document.getElementById('nzOkSt').innerHTML = `
            <div class="nz-sv"><div class="nz-sv-v">${(data.total_candles || 0).toLocaleString()}</div><div class="nz-sv-l">Candles</div></div>
            <div class="nz-sv"><div class="nz-sv-v">${data.start_date || '—'}</div><div class="nz-sv-l">Start</div></div>
            <div class="nz-sv"><div class="nz-sv-v">${data.end_date || '—'}</div><div class="nz-sv-l">End</div></div>`;
        }, 400);
      } else {
        showErr(data.message || data.error || 'Import failed');
        showSec('config'); setStep(2);
      }
    } catch (err) {
      clearInterval(iv);
      showErr('Network error: ' + err.message);
      showSec('config'); setStep(2);
    }
  }

  // ============================
  // Navigate to Import Candles
  // ============================
  function goImportCandles() {
    window._nzU.close();
    // Navigate to the Import Candles page via Nuxt router hash
    window.location.hash = '#/candles/';
    // Also click the Import Candles nav link if available
    setTimeout(() => {
      const navBtn = document.getElementById('import-candles-page-button');
      if (navBtn) navBtn.click();
    }, 100);
  }

  // ============================
  // Helpers
  // ============================
  function showSec(sec) {
    document.getElementById('nzSecUp').style.display = sec === 'upload' ? '' : 'none';
    document.getElementById('nzSecCfg').style.display = sec === 'config' ? '' : 'none';
    document.getElementById('nzSecPr').style.display = sec === 'progress' ? '' : 'none';
    document.getElementById('nzSecOk').style.display = sec === 'success' ? '' : 'none';
  }

  function setStep(n) {
    for (let i = 1; i <= 3; i++) {
      const el = document.getElementById('nzS' + i);
      el.classList.remove('on', 'ok');
      if (i < n) el.classList.add('ok');
      else if (i === n) el.classList.add('on');
    }
  }

  function showErr(msg) {
    const el = document.getElementById('nzErr');
    document.getElementById('nzErrMsg').textContent = msg;
    el.style.display = 'flex';
    setTimeout(() => { el.style.display = 'none'; }, 6000);
  }

  function fmtSize(b) {
    if (b < 1024) return b + ' B';
    if (b < 1024 * 1024) return (b / 1024).toFixed(1) + ' KB';
    return (b / (1024 * 1024)).toFixed(1) + ' MB';
  }

  // ============================
  // Modal init
  // ============================
  function initModal() {
    if (document.getElementById('nzOv')) return;
    const d = document.createElement('div');
    d.innerHTML = buildModal();
    document.body.appendChild(d.firstElementChild);

    const dz = document.getElementById('nzDz');
    const fi = document.getElementById('nzFi');
    dz.addEventListener('dragover', (e) => { e.preventDefault(); dz.classList.add('over'); });
    dz.addEventListener('dragleave', () => dz.classList.remove('over'));
    dz.addEventListener('drop', (e) => { e.preventDefault(); dz.classList.remove('over'); if (e.dataTransfer.files[0]) handleFile(e.dataTransfer.files[0]); });
    fi.addEventListener('change', (e) => { if (e.target.files[0]) handleFile(e.target.files[0]); });

    document.getElementById('nzOv').addEventListener('click', (e) => { if (e.target.id === 'nzOv') window._nzU.close(); });
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && modalOpen) window._nzU.close(); });
  }

  // ============================
  // Public API
  // ============================
  window._nzU = {
    open() { initModal(); document.getElementById('nzOv').classList.add('open'); modalOpen = true; },
    close() { const o = document.getElementById('nzOv'); if (o) o.classList.remove('open'); modalOpen = false; },
    reset() {
      csvContent = ''; parsedRows = []; parsedHeaders = []; fileName = '';
      const fi = document.getElementById('nzFi'); if (fi) fi.value = '';
      showSec('upload'); setStep(1);
      const err = document.getElementById('nzErr'); if (err) err.style.display = 'none';
    },
    doImport: doImport,
    goImportCandles: goImportCandles
  };

  // ============================
  // Init
  // ============================
  function init() {
    injectStyles();

    // Re-inject on any DOM change (SPA route changes)
    const obs = new MutationObserver(() => {
      // Only inject if we're on a backtest page and button is missing
      if (!document.getElementById('nzUploadBtn') && document.querySelector('a[href*="benchmark"]')) {
        inject();
      }
    });
    obs.observe(document.body, { childList: true, subtree: true });

    // Also check periodically for route changes
    let lastHash = location.hash;
    setInterval(() => {
      if (location.hash !== lastHash) {
        lastHash = location.hash;
        // Button might be gone after route change, re-check
        setTimeout(() => {
          if (!document.getElementById('nzUploadBtn') && document.querySelector('a[href*="benchmark"]')) inject();
        }, 300);
      }
    }, 500);

    // Initial injection attempts
    setTimeout(inject, 800);
    setTimeout(inject, 2000);
    setTimeout(inject, 4000);
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
