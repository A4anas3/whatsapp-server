#!/usr/bin/env python3
"""
WhatsApp MCP Server — Login & Config UI
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
A local web server for:
  • Setting bridge URL + testing connection
  • Scanning the WhatsApp QR code (shown live from the bridge)
  • Storing GROQ API keys for voice transcription
  • All saved to SQLite (store/whatsapp_config.db)

Usage:
    python login_ui.py

Opens http://localhost:8766 in your browser automatically.
"""

import json
import os
import sys
import threading
import urllib.error
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse

# Make sure config_store is importable from this directory
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

PORT = int(os.getenv("LOGIN_UI_PORT", "8766"))

try:
    import config_store
except ImportError:
    print("ERROR: config_store.py not found next to login_ui.py")
    sys.exit(1)

try:
    import requests as _requests
except ImportError:
    _requests = None


def _test_bridge(url: str):
    """Test bridge connection and return status dict."""
    url = url.rstrip("/")
    target = f"{url}/api/auth/status"
    try:
        if _requests is not None:
            resp = _requests.get(target, timeout=5)
            if resp.status_code == 200:
                return {"ok": True, "data": resp.json()}
            return {"ok": False, "error": f"HTTP {resp.status_code}"}
        with urllib.request.urlopen(target, timeout=5) as resp:
            if resp.status == 200:
                return {"ok": True, "data": json.loads(resp.read().decode("utf-8"))}
            return {"ok": False, "error": f"HTTP {resp.status}"}
    except urllib.error.HTTPError as e:
        return {"ok": False, "error": f"HTTP {e.code}"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def _post_bridge(url: str, path: str):
    """POST to a bridge endpoint and return (status_code, json_data)."""
    target = f"{url.rstrip('/')}{path}"
    if _requests is not None:
        resp = _requests.post(target, timeout=5)
        return resp.status_code, resp.json()
    req = urllib.request.Request(target, data=b"{}", headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"message": raw}


# ─── HTML ─────────────────────────────────────────────────────────────────────
HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>WhatsApp MCP — Setup</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet">
<style>
  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

  :root {
    --green:  #25d366;
    --green2: #128c7e;
    --teal:   #00bfa5;
    --bg-from:#050f0a;
    --bg-to:  #0a1f14;
    --card:   rgba(255,255,255,0.04);
    --border: rgba(255,255,255,0.08);
    --text:   #e8f0ec;
    --muted:  #7a9e8a;
    --red:    #ff5c72;
    --input-bg: rgba(255,255,255,0.05);
  }

  body {
    font-family: 'Inter', sans-serif;
    background: linear-gradient(135deg, var(--bg-from), var(--bg-to));
    min-height: 100vh;
    color: var(--text);
    padding: 24px;
    display: flex;
    align-items: flex-start;
    justify-content: center;
  }

  body::before {
    content:''; position:fixed; width:700px; height:700px;
    background: radial-gradient(circle, #25d36622, transparent);
    border-radius:50%; top:-200px; left:-200px;
    pointer-events:none; z-index:0;
  }
  body::after {
    content:''; position:fixed; width:500px; height:500px;
    background: radial-gradient(circle, #00bfa522, transparent);
    border-radius:50%; bottom:-150px; right:-100px;
    pointer-events:none; z-index:0;
  }

  .page { position:relative; z-index:1; width:100%; max-width:860px; padding-top: 12px; }

  /* Header */
  .header { text-align:center; margin-bottom:32px; }
  .logo {
    width:64px; height:64px;
    background: linear-gradient(135deg, var(--green), var(--teal));
    border-radius:20px;
    display:inline-flex; align-items:center; justify-content:center;
    font-size:30px; margin-bottom:14px;
    box-shadow: 0 8px 32px rgba(37,211,102,0.35);
  }
  .header h1 {
    font-size:22px; font-weight:700;
    background: linear-gradient(90deg, var(--green), var(--teal));
    -webkit-background-clip:text; -webkit-text-fill-color:transparent;
    background-clip:text;
  }
  .header p { font-size:13px; color:var(--muted); margin-top:6px; }

  /* Step tabs */
  .tabs {
    display:flex; gap:8px; margin-bottom:24px;
    background: var(--card);
    border:1px solid var(--border);
    border-radius:16px; padding:6px;
  }
  .tab {
    flex:1; padding:10px 8px; border-radius:12px;
    border:none; cursor:pointer;
    font-family:inherit; font-size:13px; font-weight:500;
    color:var(--muted); background:transparent;
    transition:all 0.2s;
    display:flex; align-items:center; justify-content:center; gap:6px;
  }
  .tab.active {
    background: linear-gradient(135deg, rgba(37,211,102,0.2), rgba(0,191,165,0.15));
    color:var(--green); border:1px solid rgba(37,211,102,0.25);
  }
  .tab:hover:not(.active) { color:var(--text); }

  /* Cards */
  .card {
    background: var(--card); border:1px solid var(--border);
    border-radius:20px; padding:28px;
    backdrop-filter:blur(20px);
    box-shadow:0 20px 60px rgba(0,0,0,0.4);
    margin-bottom:16px;
  }
  .card-title { font-size:16px; font-weight:600; margin-bottom:6px; }
  .card-sub { font-size:13px; color:var(--muted); margin-bottom:22px; line-height:1.5; }

  /* Grid for side-by-side panels */
  .grid-2 { display:grid; grid-template-columns:1fr 1fr; gap:16px; }
  @media(max-width:640px) { .grid-2 { grid-template-columns:1fr; } }

  /* Fields */
  .field { margin-bottom:14px; }
  .field label {
    display:block; font-size:11px; font-weight:600;
    color:var(--muted); text-transform:uppercase;
    letter-spacing:.07em; margin-bottom:6px;
  }
  .field input, .field textarea {
    width:100%; padding:11px 13px;
    background:var(--input-bg); border:1px solid var(--border);
    border-radius:10px; color:var(--text);
    font-size:14px; font-family:inherit; outline:none;
    transition:all .2s;
  }
  .field input:focus, .field textarea:focus {
    border-color:var(--green);
    box-shadow:0 0 0 3px rgba(37,211,102,0.15);
  }
  .field input::placeholder { color:rgba(255,255,255,0.2); }
  .field .hint { font-size:11px; color:var(--muted); margin-top:5px; }
  .field textarea { resize:vertical; min-height:80px; line-height:1.5; }

  /* Buttons */
  .btn {
    padding:11px 20px; border-radius:10px; border:none;
    font-size:14px; font-weight:600; font-family:inherit;
    cursor:pointer; transition:all .2s;
    display:inline-flex; align-items:center; gap:7px;
  }
  .btn-green {
    background: linear-gradient(135deg, var(--green), var(--teal));
    color:#000;
    box-shadow:0 4px 16px rgba(37,211,102,0.3);
  }
  .btn-green:hover { transform:translateY(-1px); box-shadow:0 8px 24px rgba(37,211,102,0.4); }
  .btn-green:disabled { opacity:.5; cursor:not-allowed; transform:none; }
  .btn-ghost {
    background:transparent; border:1px solid var(--border);
    color:var(--muted);
  }
  .btn-ghost:hover { background:rgba(255,255,255,0.05); color:var(--text); }

  /* Status badge */
  .status-badge {
    display:inline-flex; align-items:center; gap:6px;
    padding:5px 12px; border-radius:20px;
    font-size:12px; font-weight:600;
  }
  .status-badge .dot {
    width:7px; height:7px; border-radius:50%;
  }
  .badge-ok { background:rgba(37,211,102,.12); color:var(--green); border:1px solid rgba(37,211,102,.25); }
  .badge-ok .dot { background:var(--green); box-shadow:0 0 6px var(--green); animation: pulse 1.5s infinite; }
  .badge-err { background:rgba(255,92,114,.1); color:var(--red); border:1px solid rgba(255,92,114,.25); }
  .badge-err .dot { background:var(--red); }
  .badge-warn { background:rgba(255,180,0,.1); color:#ffb400; border:1px solid rgba(255,180,0,.25); }
  .badge-warn .dot { background:#ffb400; }
  @keyframes pulse { 0%,100%{opacity:1} 50%{opacity:.4} }

  /* QR frame */
  .qr-wrap {
    background: rgba(0,0,0,.3); border:1px solid var(--border);
    border-radius:16px; overflow:hidden;
    min-height:420px; display:flex; flex-direction:column;
  }
  .qr-toolbar {
    padding:10px 14px; border-bottom:1px solid var(--border);
    display:flex; align-items:center; justify-content:space-between;
    font-size:12px; color:var(--muted);
  }
  .qr-toolbar .dot-row { display:flex; gap:5px; }
  .qr-toolbar .dot-row span {
    width:10px; height:10px; border-radius:50%;
  }
  iframe#qrFrame {
    width:100%; flex:1; border:none;
    min-height:380px;
    background: #fff;
  }
  .qr-placeholder {
    flex:1; display:flex; flex-direction:column;
    align-items:center; justify-content:center;
    gap:12px; padding:40px 20px; text-align:center;
    color:var(--muted);
  }
  .qr-placeholder .icon { font-size:48px; opacity:.4; }

  /* Info box */
  .info-box {
    background:rgba(37,211,102,.07); border:1px solid rgba(37,211,102,.2);
    border-radius:10px; padding:12px 14px;
    font-size:13px; color:#80e4a0; line-height:1.5;
    margin-bottom:16px;
  }
  .error-box {
    background:rgba(255,92,114,.1); border:1px solid rgba(255,92,114,.3);
    border-radius:10px; padding:12px 14px;
    font-size:13px; color:#ff8099; margin-bottom:16px;
    display:flex; gap:8px; align-items:flex-start;
  }
  .error-box.hidden { display:none; }

  /* Config table */
  .config-row {
    display:flex; justify-content:space-between;
    align-items:center;
    padding:10px 0; border-bottom:1px solid var(--border);
    font-size:13px;
  }
  .config-row:last-child { border-bottom:none; }
  .config-row .k { color:var(--muted); font-weight:500; min-width:180px; }
  .config-row .v {
    font-family:'Courier New',monospace; font-size:12px;
    color:#a0f0c0; max-width:340px;
    overflow:hidden; text-overflow:ellipsis; white-space:nowrap;
  }

  /* Panel */
  .panel { display:none; }
  .panel.active { display:block; animation:fadeIn .25s ease; }
  @keyframes fadeIn { from{opacity:0;transform:translateY(5px)} to{opacity:1;transform:translateY(0)} }

  /* Spinner */
  .spinner {
    width:16px; height:16px; border:2px solid rgba(0,0,0,.3);
    border-top-color:#000; border-radius:50%;
    animation:spin .6s linear infinite;
  }
  @keyframes spin { to{transform:rotate(360deg)} }

  .divider { border:none; border-top:1px solid var(--border); margin:18px 0; }

  .footer { text-align:center; font-size:12px; color:rgba(255,255,255,.15); margin-top:20px; }

  .groq-key-list { display:flex; flex-direction:column; gap:8px; margin-bottom:12px; }
  .groq-key-item {
    display:flex; align-items:center; gap:8px;
    background:rgba(0,0,0,.25); border:1px solid var(--border);
    border-radius:10px; padding:8px 12px;
    font-size:12px; font-family:monospace; color:#a0f0c0;
  }
  .groq-key-item .remove-btn {
    margin-left:auto; background:none; border:none;
    color:var(--red); cursor:pointer; font-size:14px;
    padding:0 4px; opacity:.6; transition:opacity .2s;
  }
  .groq-key-item .remove-btn:hover { opacity:1; }
</style>
</head>
<body>
<div class="page">

  <div class="header">
    <div class="logo">📱</div>
    <h1>WhatsApp MCP Setup</h1>
    <p>Configure your bridge connection and credentials</p>
  </div>

  <!-- Tab navigation -->
  <div class="tabs">
    <button class="tab active" onclick="showPanel('bridge')" id="tab-bridge">
      🔗 Bridge Connection
    </button>
    <button class="tab" onclick="showPanel('qr')" id="tab-qr">
      📷 QR Login
    </button>
    <button class="tab" onclick="showPanel('groq')" id="tab-groq">
      🎙️ GROQ API Keys
    </button>
    <button class="tab" onclick="showPanel('status')" id="tab-status">
      ⚙️ Config Status
    </button>
  </div>

  <!-- ─── Panel 1: Bridge ──────────────────────────────────────────────── -->
  <div class="panel active" id="panel-bridge">
    <div class="card">
      <div class="card-title">WhatsApp Bridge URL</div>
      <div class="card-sub">
        The Go bridge runs as a local HTTP server. Enter its address here.
        Default is <code style="color:var(--green)">http://localhost:8080</code> when running locally,
        or your server IP/domain when deployed.
      </div>

      <div class="error-box hidden" id="bridge-error">
        <span>⚠️</span><span id="bridge-error-text"></span>
      </div>

      <div class="field">
        <label>Bridge URL</label>
        <input type="text" id="bridgeUrl" placeholder="http://localhost:8080" autocomplete="off">
        <div class="hint">Include protocol (http/https) and port. No trailing slash needed.</div>
      </div>

      <div style="display:flex;gap:10px;align-items:center;margin-top:4px;">
        <button class="btn btn-green" id="btnSaveBridge" onclick="saveBridge()">
          💾 Save & Test
        </button>
        <div id="bridgeStatus" style="display:none"></div>
      </div>

      <hr class="divider">
      <div class="card-title" style="margin-bottom:10px;">Optional: Webhook URL</div>
      <div class="field">
        <label>Webhook URL</label>
        <input type="text" id="webhookUrl" placeholder="https://your-server.com/webhook">
        <div class="hint">When set, the bridge POSTs every incoming message to this URL in real-time.</div>
      </div>
      <button class="btn btn-ghost" onclick="saveWebhook()">Save Webhook</button>
      <span id="webhookMsg" style="font-size:12px;color:var(--green);margin-left:10px;display:none">✓ Saved</span>
    </div>
  </div>

  <!-- ─── Panel 2: QR ──────────────────────────────────────────────────── -->
  <div class="panel" id="panel-qr">
    <div class="grid-2">
      <div>
        <div class="card" style="height:100%;">
          <div class="card-title">How to Scan</div>
          <div class="card-sub">Link your WhatsApp account by scanning the QR code with your phone.</div>
          <div style="font-size:13px;line-height:2;color:var(--muted);">
            <div>1️⃣ Open WhatsApp on your phone</div>
            <div>2️⃣ Go to <strong style="color:var(--text)">Settings → Linked Devices</strong></div>
            <div>3️⃣ Tap <strong style="color:var(--text)">Link a Device</strong></div>
            <div>4️⃣ Point camera at the QR code →</div>
          </div>
          <hr class="divider">
          <div style="margin-bottom:12px;font-size:13px;color:var(--muted)">Connection status:</div>
          <div id="qrConnStatus"><span class="status-badge badge-warn"><span class="dot"></span>Checking...</span></div>
          <div style="margin-top:16px;display:flex;gap:8px;flex-wrap:wrap;">
            <button class="btn btn-ghost" onclick="refreshQr()" style="font-size:13px;padding:9px 14px;">🔄 Refresh QR</button>
            <button class="btn btn-ghost" onclick="reloginBridge()" style="font-size:13px;padding:9px 14px;">⚡ New QR</button>
            <button class="btn btn-ghost" onclick="checkConnected()" style="font-size:13px;padding:9px 14px;">✓ Check Status</button>
          </div>
        </div>
      </div>
      <div>
        <div class="qr-wrap">
          <div class="qr-toolbar">
            <div class="dot-row">
              <span style="background:#ff5f57"></span>
              <span style="background:#febc2e"></span>
              <span style="background:#28c840"></span>
            </div>
            <span>WhatsApp QR — Bridge</span>
            <span id="qrBridgeLabel" style="font-size:11px"></span>
          </div>
          <div id="qrPlaceholder" class="qr-placeholder">
            <div class="icon">📷</div>
            <div>Save the bridge URL first,<br>then click <strong>Load QR</strong></div>
            <button class="btn btn-green" onclick="loadQr()" style="margin-top:8px">Load QR Code</button>
          </div>
          <iframe id="qrFrame" style="display:none"></iframe>
        </div>
      </div>
    </div>
  </div>

  <!-- ─── Panel 3: GROQ ────────────────────────────────────────────────── -->
  <div class="panel" id="panel-groq">
    <div class="card">
      <div class="card-title">GROQ API Keys</div>
      <div class="card-sub">
        Add one or more GROQ API keys for WhatsApp voice note transcription.
        Multiple keys enable round-robin rotation to avoid rate limits.
        Get keys free at <a href="https://console.groq.com" target="_blank" style="color:var(--green)">console.groq.com</a>.
      </div>

      <div class="groq-key-list" id="groqKeyList"></div>

      <div style="display:flex;gap:8px;margin-bottom:12px;">
        <input type="text" id="newGroqKey" placeholder="gsk_..." style="flex:1;padding:10px 13px;background:var(--input-bg);border:1px solid var(--border);border-radius:10px;color:var(--text);font-size:13px;font-family:monospace;outline:none;">
        <button class="btn btn-green" onclick="addGroqKey()">＋ Add</button>
      </div>

      <div class="info-box">
        💡 Keys are stored in <code>store/whatsapp_config.db</code> and loaded automatically when the MCP server starts.
        No need to set <code>GROQ_API_KEY</code> in .env once saved here.
      </div>

      <button class="btn btn-green" id="btnSaveGroq" onclick="saveGroqKeys()">💾 Save Keys</button>
      <span id="groqSaveMsg" style="font-size:12px;color:var(--green);margin-left:10px;display:none">✓ Saved</span>
    </div>
  </div>

  <!-- ─── Panel 4: Status ──────────────────────────────────────────────── -->
  <div class="panel" id="panel-status">
    <div class="card">
      <div class="card-title">Stored Configuration</div>
      <div class="card-sub">All values saved in <code>store/whatsapp_config.db</code></div>
      <div id="configTable"><div style="color:var(--muted);font-size:13px">Loading...</div></div>
      <hr class="divider">
      <button class="btn btn-ghost" onclick="loadConfig()" style="font-size:13px">🔄 Refresh</button>
    </div>

    <div class="card">
      <div class="card-title">Bridge Connection Test</div>
      <div id="bridgeLiveStatus"><span style="color:var(--muted);font-size:13px">Click test to check</span></div>
      <button class="btn btn-green" onclick="testBridgeLive()" style="margin-top:14px;font-size:13px;">
        ⚡ Test Connection Now
      </button>
    </div>
  </div>

  <div class="footer">Runs on localhost:""" + str(PORT) + """ · All data stored locally in store/whatsapp_config.db</div>
</div>

<script>
const $ = id => document.getElementById(id);

let groqKeys = [];

// ── Panel switching ───────────────────────────────────────────────────────
function showPanel(name) {
  document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  $('panel-' + name).classList.add('active');
  $('tab-' + name).classList.add('active');
  if (name === 'status') loadConfig();
  if (name === 'qr') checkConnected();
  else stopQrPolling();
}

// ── API helpers ───────────────────────────────────────────────────────────
async function api(endpoint, body={}) {
  const r = await fetch(endpoint, {
    method:'POST',
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify(body)
  });
  return r.json();
}
async function apiGet(endpoint) {
  return (await fetch(endpoint)).json();
}

// ── Bridge ────────────────────────────────────────────────────────────────
async function saveBridge() {
  const url = $('bridgeUrl').value.trim();
  if (!url) { showBridgeError('Please enter the bridge URL.'); return; }
  if (!url.startsWith('http')) { showBridgeError('URL must start with http:// or https://'); return; }

  const btn = $('btnSaveBridge');
  btn.disabled = true;
  btn.innerHTML = '<div class="spinner"></div> Testing...';
  hideBridgeError();

  const r = await api('/action/save-bridge', { url });
  btn.disabled = false;
  btn.innerHTML = '💾 Save & Test';

  const statusEl = $('bridgeStatus');
  statusEl.style.display = 'inline-flex';

  if (r.ok) {
    const connected = r.connected;
    const loggedIn  = r.logged_in;
    if (connected && loggedIn) {
      statusEl.innerHTML = '<span class="status-badge badge-ok"><span class="dot"></span>Connected & Logged In</span>';
    } else if (connected) {
      statusEl.innerHTML = '<span class="status-badge badge-warn"><span class="dot"></span>Connected — Scan QR to login</span>';
    } else {
      statusEl.innerHTML = '<span class="status-badge badge-err"><span class="dot"></span>Bridge not reachable</span>';
    }
    $('qrBridgeLabel').textContent = url;
  } else {
    showBridgeError(r.error || 'Failed to save.');
    statusEl.innerHTML = '<span class="status-badge badge-err"><span class="dot"></span>Unreachable</span>';
  }
}

function showBridgeError(msg) {
  $('bridge-error').classList.remove('hidden');
  $('bridge-error-text').textContent = msg;
}
function hideBridgeError() {
  $('bridge-error').classList.add('hidden');
}

async function saveWebhook() {
  const url = $('webhookUrl').value.trim();
  const r = await api('/action/save-webhook', { url });
  if (r.ok) {
    const msg = $('webhookMsg');
    msg.style.display = 'inline';
    setTimeout(() => msg.style.display='none', 2500);
  }
}

// ── QR ────────────────────────────────────────────────────────────────────
let qrPollTimer = null;

function startQrPolling() {
  stopQrPolling();
  qrPollTimer = setInterval(checkConnected, 3000);
}

function stopQrPolling() {
  if (qrPollTimer) {
    clearInterval(qrPollTimer);
    qrPollTimer = null;
  }
}

async function loadQr() {
  const r = await apiGet('/action/get-bridge-url');
  const bridgeUrl = r.url || 'http://localhost:8080';
  $('qrPlaceholder').style.display = 'none';
  $('qrFrame').style.display = 'block';
  $('qrFrame').src = bridgeUrl + '/qr';
  $('qrBridgeLabel').textContent = bridgeUrl;
  startQrPolling();
  checkConnected();
}

function refreshQr() {
  const frame = $('qrFrame');
  if (frame.src) { frame.src = frame.src; }
  else loadQr();
}

async function reloginBridge() {
  await api('/action/relogin', {});
  refreshQr();
  startQrPolling();
  setTimeout(checkConnected, 700);
}

async function checkConnected() {
  const el = $('qrConnStatus');
  const r = await apiGet('/action/check-auth');
  if (r.logged_in && r.connected) {
    stopQrPolling();
    el.innerHTML = '<span class="status-badge badge-ok"><span class="dot"></span>Connected &amp; Logged In ✓</span>';
    $('qrFrame').style.display = 'none';
    $('qrPlaceholder').innerHTML = `
      <div style="font-size:40px">✅</div>
      <div style="font-size:15px;font-weight:600;color:#25d366">WhatsApp Connected</div>
      <div style="font-size:13px;color:var(--muted)">${r.push_name ? r.push_name + ' · ' : ''}${r.phone || 'Account linked'}</div>
    `;
    $('qrPlaceholder').style.display = 'flex';
  } else if (r.logged_in) {
    el.innerHTML = '<span class="status-badge badge-warn"><span class="dot"></span>Logged In — Reconnecting...</span>';
    startQrPolling();
  } else if (r.connected || r.state) {
    el.innerHTML = '<span class="status-badge badge-err"><span class="dot"></span>Logged Out — Scan QR</span>';
    if (!$('qrFrame').src) loadQr();
    startQrPolling();
  } else {
    el.innerHTML = '<span class="status-badge badge-err"><span class="dot"></span>Bridge not reachable</span>';
  }
}

// ── GROQ Keys ─────────────────────────────────────────────────────────────
function renderGroqKeys() {
  const list = $('groqKeyList');
  if (groqKeys.length === 0) {
    list.innerHTML = '<div style="color:var(--muted);font-size:13px;padding:8px 0">No keys added yet.</div>';
    return;
  }
  list.innerHTML = groqKeys.map((k, i) =>
    `<div class="groq-key-item">
      <span>${k.slice(0,8)}••••••••${k.slice(-6)}</span>
      <button class="remove-btn" onclick="removeGroqKey(${i})">✕</button>
    </div>`
  ).join('');
}

function addGroqKey() {
  const k = $('newGroqKey').value.trim();
  if (!k) return;
  if (!k.startsWith('gsk_')) { alert('GROQ keys start with gsk_'); return; }
  if (groqKeys.includes(k)) { alert('Key already added.'); return; }
  groqKeys.push(k);
  $('newGroqKey').value = '';
  renderGroqKeys();
}

function removeGroqKey(i) {
  groqKeys.splice(i, 1);
  renderGroqKeys();
}

async function saveGroqKeys() {
  const btn = $('btnSaveGroq');
  btn.disabled = true;
  const r = await api('/action/save-groq-keys', { keys: groqKeys });
  btn.disabled = false;
  if (r.ok) {
    const msg = $('groqSaveMsg');
    msg.style.display = 'inline';
    setTimeout(() => msg.style.display='none', 2500);
  }
}

// ── Config Status ─────────────────────────────────────────────────────────
async function loadConfig() {
  const r = await apiGet('/action/all-config');
  const el = $('configTable');
  if (!r.config || Object.keys(r.config).length === 0) {
    el.innerHTML = '<div style="color:var(--muted);font-size:13px">No configuration saved yet.</div>';
    return;
  }
  el.innerHTML = Object.entries(r.config).map(([k, v]) => {
    let val = v.value || '—';
    if (k === 'groq_api_keys') val = val.split(',').map(x => x.slice(0,8)+'..').join(', ');
    return `<div class="config-row">
      <span class="k">${k}</span>
      <span class="v" title="${v.value}">${val}</span>
      <span style="font-size:11px;color:var(--muted);min-width:140px;text-align:right">${(v.updated_at||'').slice(0,16).replace('T',' ')}</span>
    </div>`;
  }).join('');
}

async function testBridgeLive() {
  const el = $('bridgeLiveStatus');
  el.innerHTML = '<span style="color:var(--muted);font-size:13px">Testing...</span>';
  const r = await apiGet('/action/check-auth');
  if (r.logged_in) {
    el.innerHTML = `<span class="status-badge badge-ok"><span class="dot"></span>Bridge reachable & logged in</span>
      <div style="font-size:12px;color:var(--muted);margin-top:8px">Phone: ${r.phone || '—'} · JID: ${r.jid || '—'}</div>`;
  } else if (r.connected) {
    el.innerHTML = '<span class="status-badge badge-warn"><span class="dot"></span>Bridge reachable — not logged in (scan QR)</span>';
  } else {
    el.innerHTML = `<span class="status-badge badge-err"><span class="dot"></span>Cannot reach bridge</span>
      <div style="font-size:12px;color:var(--muted);margin-top:8px">${r.error||''}</div>`;
  }
}

// ── Init ──────────────────────────────────────────────────────────────────
(async () => {
  // Pre-fill saved bridge URL (or default local bridge)
  const r = await apiGet('/action/get-bridge-url');
  $('bridgeUrl').value = r.url || 'http://localhost:8080';

  // Pre-fill webhook
  const w = await apiGet('/action/get-webhook');
  if (w.url) $('webhookUrl').value = w.url;

  // Load GROQ keys
  const g = await apiGet('/action/get-groq-keys');
  groqKeys = g.keys || [];
  renderGroqKeys();
})();
</script>
</body>
</html>
"""


# ─── HTTP Handler ─────────────────────────────────────────────────────────────
class Handler(BaseHTTPRequestHandler):

    def log_message(self, fmt, *args):
        pass  # suppress logs

    def _json(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", len(body))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(n)) if n else {}

    def do_GET(self):
        path = urlparse(self.path).path

        if path in ("/", "/index.html"):
            body = HTML.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", len(body))
            self.end_headers()
            self.wfile.write(body)

        elif path == "/action/get-bridge-url":
            url = config_store.get(config_store.KEY_BRIDGE_URL, "")
            self._json({"url": url})

        elif path == "/action/get-webhook":
            url = config_store.get_webhook_url() or ""
            self._json({"url": url})

        elif path == "/action/get-groq-keys":
            self._json({"keys": config_store.get_groq_keys()})

        elif path == "/action/check-auth":
            bridge_url = config_store.get_bridge_url(
                env_fallback=os.getenv("WHATSAPP_BRIDGE_URL"),
                default="http://localhost:8080",
            )
            result = _test_bridge(bridge_url)
            if result["ok"]:
                data = result["data"]
                self._json({
                    "connected": data.get("connected", False),
                    "logged_in": data.get("logged_in", False),
                    "phone": data.get("phone"),
                    "jid": data.get("jid"),
                    "push_name": data.get("push_name"),
                    "state": data.get("state"),
                    "qr_available": data.get("qr_available", False),
                })
            else:
                self._json({"connected": False, "logged_in": False, "error": result["error"]})

        elif path == "/action/all-config":
            self._json({"config": config_store.all_config()})

        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        path = urlparse(self.path).path
        body = self._body()

        if path == "/action/save-bridge":
            url = (body.get("url") or "").rstrip("/")
            if not url:
                self._json({"ok": False, "error": "URL required"})
                return
            config_store.set(config_store.KEY_BRIDGE_URL, url)
            result = _test_bridge(url)
            if result["ok"]:
                data = result["data"]
                self._json({
                    "ok": True,
                    "connected": True,
                    "logged_in": data.get("logged_in", False),
                    "phone": data.get("phone"),
                })
            else:
                # Saved even if unreachable — user may start bridge later
                self._json({"ok": True, "connected": False, "error": result["error"]})

        elif path == "/action/save-webhook":
            url = (body.get("url") or "").strip()
            if url:
                config_store.set(config_store.KEY_WEBHOOK_URL, url)
            else:
                config_store.delete(config_store.KEY_WEBHOOK_URL)
            self._json({"ok": True})

        elif path == "/action/save-groq-keys":
            keys = [k.strip() for k in (body.get("keys") or []) if k.strip()]
            config_store.set_groq_keys(keys)
            self._json({"ok": True, "count": len(keys)})

        elif path == "/action/relogin":
            bridge_url = config_store.get_bridge_url(
                env_fallback=os.getenv("WHATSAPP_BRIDGE_URL"),
                default="http://localhost:8080",
            ).rstrip("/")
            try:
                status_code, data = _post_bridge(bridge_url, "/api/auth/relogin")
                self._json({"ok": status_code == 200, "status": status_code, "data": data})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, 502)

        else:
            self._json({"ok": False, "error": "Unknown endpoint"}, 404)


# ─── Main ─────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    url = f"http://localhost:{PORT}"
    server = HTTPServer(("127.0.0.1", PORT), Handler)

    print()
    print("  ╔══════════════════════════════════════════════╗")
    print("  ║    WhatsApp MCP Server — Setup UI            ║")
    print(f"  ║    Open: {url:<36}║")
    print("  ║    Press Ctrl+C to stop                      ║")
    print("  ╚══════════════════════════════════════════════╝")
    print()
    print(f"  Config DB: {config_store.DB_PATH}")
    print()

    if "--no-browser" not in sys.argv and os.getenv("WHATSAPP_LOGIN_UI_NO_BROWSER") != "1":
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Stopped.")
        server.shutdown()
