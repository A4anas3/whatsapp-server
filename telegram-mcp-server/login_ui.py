#!/usr/bin/env python3
"""
Telegram MCP Server — Login UI
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
A local web server that walks you through Telegram authentication step-by-step.
Run once to create your session, then the MCP server works automatically.

Usage:
    python login_ui.py

Opens http://localhost:8765 in your browser automatically.
"""

import asyncio
import json
import os
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

PORT = 8765
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SESSION_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "store", "telegram"))
os.makedirs(SESSION_DIR, exist_ok=True)

# ─── Global session state ────────────────────────────────────────────────────
state = {
    "step": "credentials",   # credentials → phone → code → 2fa → done
    "api_id": None,
    "api_hash": None,
    "phone": None,
    "phone_code_hash": None,
    "client": None,
    "session_string": None,
    "session_path": None,
    "account_info": None,
    "error": None,
    "account_name": "agent_session",
}
state_lock = threading.Lock()

# ─── Background asyncio loop for Telethon ────────────────────────────────────
loop = asyncio.new_event_loop()
threading.Thread(target=lambda: (asyncio.set_event_loop(loop), loop.run_forever()), daemon=True).start()

def run_async(coro, timeout=30):
    return asyncio.run_coroutine_threadsafe(coro, loop).result(timeout=timeout)

# ─── Telethon operations ─────────────────────────────────────────────────────
async def _connect(api_id, api_hash, session_name):
    from telethon import TelegramClient
    session_path = os.path.join(SESSION_DIR, session_name)
    client = TelegramClient(session_path, int(api_id), api_hash)
    await client.connect()
    return client, session_path

async def _send_code(client, phone):
    result = await client.send_code_request(phone)
    return result.phone_code_hash

async def _sign_in(client, phone, code, phone_code_hash):
    from telethon.errors import SessionPasswordNeededError
    try:
        await client.sign_in(phone, code, phone_code_hash=phone_code_hash)
        return "done"
    except SessionPasswordNeededError:
        return "2fa"

async def _sign_in_2fa(client, password):
    await client.sign_in(password=password)

async def _get_session_string(client):
    from telethon.sessions import StringSession
    return StringSession.save(client.session)

async def _get_me(client):
    me = await client.get_me()
    return {
        "id": me.id,
        "name": f"{me.first_name or ''} {me.last_name or ''}".strip(),
        "username": f"@{me.username}" if me.username else "No username",
        "phone": f"+{me.phone}" if me.phone else "Hidden",
    }

# ─── HTML UI ─────────────────────────────────────────────────────────────────
HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Telegram MCP — Login</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet">
<style>
  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

  :root {
    --bg-from: #06061a;
    --bg-to: #12082b;
    --card: rgba(255,255,255,0.04);
    --card-border: rgba(255,255,255,0.08);
    --purple: #7c5cbf;
    --purple-light: #9d7ee0;
    --cyan: #00c8ff;
    --green: #00e5a0;
    --red: #ff4f6e;
    --text: #e8e8f0;
    --text-muted: #8885a0;
    --input-bg: rgba(255,255,255,0.05);
    --input-border: rgba(255,255,255,0.12);
    --input-focus: rgba(124,92,191,0.5);
  }

  body {
    font-family: 'Inter', sans-serif;
    background: linear-gradient(135deg, var(--bg-from) 0%, var(--bg-to) 100%);
    min-height: 100vh;
    display: flex;
    align-items: center;
    justify-content: center;
    color: var(--text);
    padding: 24px;
    overflow-x: hidden;
  }

  /* Ambient blobs */
  body::before, body::after {
    content: '';
    position: fixed;
    border-radius: 50%;
    filter: blur(120px);
    opacity: 0.15;
    pointer-events: none;
    z-index: 0;
  }
  body::before {
    width: 600px; height: 600px;
    background: radial-gradient(circle, #7c5cbf, transparent);
    top: -150px; left: -150px;
  }
  body::after {
    width: 500px; height: 500px;
    background: radial-gradient(circle, #00c8ff, transparent);
    bottom: -150px; right: -150px;
  }

  .wrapper {
    position: relative;
    z-index: 1;
    width: 100%;
    max-width: 480px;
  }

  /* Header */
  .header {
    text-align: center;
    margin-bottom: 32px;
  }
  .header .logo {
    width: 64px; height: 64px;
    background: linear-gradient(135deg, var(--purple), var(--cyan));
    border-radius: 20px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-size: 30px;
    margin-bottom: 16px;
    box-shadow: 0 8px 32px rgba(124,92,191,0.4);
  }
  .header h1 {
    font-size: 22px;
    font-weight: 700;
    background: linear-gradient(90deg, var(--purple-light), var(--cyan));
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
  }
  .header p {
    font-size: 13px;
    color: var(--text-muted);
    margin-top: 6px;
  }

  /* Step indicator */
  .steps {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 0;
    margin-bottom: 28px;
  }
  .step-dot {
    width: 32px; height: 32px;
    border-radius: 50%;
    border: 2px solid var(--card-border);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 12px;
    font-weight: 600;
    color: var(--text-muted);
    background: var(--card);
    transition: all 0.3s ease;
    flex-shrink: 0;
  }
  .step-dot.active {
    border-color: var(--purple);
    background: linear-gradient(135deg, var(--purple), var(--purple-light));
    color: white;
    box-shadow: 0 0 16px rgba(124,92,191,0.5);
  }
  .step-dot.done {
    border-color: var(--green);
    background: rgba(0,229,160,0.15);
    color: var(--green);
  }
  .step-line {
    flex: 1;
    height: 2px;
    background: var(--card-border);
    max-width: 48px;
    transition: background 0.3s ease;
  }
  .step-line.done { background: var(--green); }

  /* Card */
  .card {
    background: var(--card);
    border: 1px solid var(--card-border);
    border-radius: 24px;
    padding: 32px;
    backdrop-filter: blur(20px);
    box-shadow: 0 24px 64px rgba(0,0,0,0.4);
  }

  .card-title {
    font-size: 18px;
    font-weight: 600;
    margin-bottom: 6px;
  }
  .card-subtitle {
    font-size: 13px;
    color: var(--text-muted);
    margin-bottom: 28px;
    line-height: 1.5;
  }
  .card-subtitle a {
    color: var(--cyan);
    text-decoration: none;
  }
  .card-subtitle a:hover { text-decoration: underline; }

  /* Form inputs */
  .field {
    margin-bottom: 16px;
  }
  .field label {
    display: block;
    font-size: 12px;
    font-weight: 500;
    color: var(--text-muted);
    margin-bottom: 6px;
    text-transform: uppercase;
    letter-spacing: 0.06em;
  }
  .field input {
    width: 100%;
    padding: 12px 14px;
    background: var(--input-bg);
    border: 1px solid var(--input-border);
    border-radius: 12px;
    color: var(--text);
    font-size: 15px;
    font-family: inherit;
    outline: none;
    transition: all 0.2s ease;
  }
  .field input:focus {
    border-color: var(--purple);
    box-shadow: 0 0 0 3px var(--input-focus);
    background: rgba(124,92,191,0.06);
  }
  .field input::placeholder { color: rgba(255,255,255,0.2); }
  .field .hint {
    font-size: 11px;
    color: var(--text-muted);
    margin-top: 5px;
  }

  /* Buttons */
  .btn {
    width: 100%;
    padding: 13px;
    border-radius: 12px;
    border: none;
    font-size: 15px;
    font-weight: 600;
    font-family: inherit;
    cursor: pointer;
    transition: all 0.2s ease;
    margin-top: 8px;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
  }
  .btn-primary {
    background: linear-gradient(135deg, var(--purple), var(--purple-light));
    color: white;
    box-shadow: 0 4px 20px rgba(124,92,191,0.35);
  }
  .btn-primary:hover { transform: translateY(-1px); box-shadow: 0 8px 28px rgba(124,92,191,0.5); }
  .btn-primary:active { transform: translateY(0); }
  .btn-primary:disabled { opacity: 0.5; cursor: not-allowed; transform: none; }

  .btn-ghost {
    background: transparent;
    border: 1px solid var(--card-border);
    color: var(--text-muted);
  }
  .btn-ghost:hover { background: var(--card); color: var(--text); }

  /* Spinner */
  .spinner {
    width: 18px; height: 18px;
    border: 2px solid rgba(255,255,255,0.3);
    border-top-color: white;
    border-radius: 50%;
    animation: spin 0.7s linear infinite;
  }
  @keyframes spin { to { transform: rotate(360deg); } }

  /* Error */
  .error-box {
    background: rgba(255,79,110,0.1);
    border: 1px solid rgba(255,79,110,0.3);
    border-radius: 12px;
    padding: 12px 14px;
    font-size: 13px;
    color: #ff8099;
    margin-bottom: 16px;
    display: flex;
    align-items: flex-start;
    gap: 8px;
    line-height: 1.5;
  }
  .error-box.hidden { display: none; }

  /* Info box */
  .info-box {
    background: rgba(0,200,255,0.07);
    border: 1px solid rgba(0,200,255,0.2);
    border-radius: 12px;
    padding: 12px 14px;
    font-size: 13px;
    color: #80e4ff;
    margin-bottom: 20px;
    line-height: 1.5;
  }

  /* Success screen */
  .success-icon {
    width: 72px; height: 72px;
    background: rgba(0,229,160,0.12);
    border: 2px solid var(--green);
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 32px;
    margin: 0 auto 20px;
    box-shadow: 0 0 32px rgba(0,229,160,0.25);
  }
  .account-card {
    background: rgba(0,229,160,0.06);
    border: 1px solid rgba(0,229,160,0.2);
    border-radius: 12px;
    padding: 14px;
    margin-bottom: 20px;
  }
  .account-row {
    display: flex;
    justify-content: space-between;
    font-size: 13px;
    padding: 3px 0;
  }
  .account-row span:first-child { color: var(--text-muted); }
  .account-row span:last-child { font-weight: 500; }

  .session-block {
    margin-bottom: 16px;
  }
  .session-block label {
    display: block;
    font-size: 11px;
    font-weight: 600;
    color: var(--text-muted);
    text-transform: uppercase;
    letter-spacing: 0.08em;
    margin-bottom: 6px;
  }
  .session-string-wrap {
    display: flex;
    gap: 8px;
  }
  .session-string {
    flex: 1;
    background: rgba(0,0,0,0.3);
    border: 1px solid var(--card-border);
    border-radius: 10px;
    padding: 10px 12px;
    font-size: 11px;
    font-family: 'Courier New', monospace;
    color: #a0f0d0;
    word-break: break-all;
    max-height: 72px;
    overflow-y: auto;
    line-height: 1.4;
  }
  .copy-btn {
    padding: 0 14px;
    background: rgba(255,255,255,0.06);
    border: 1px solid var(--card-border);
    border-radius: 10px;
    color: var(--text-muted);
    font-size: 13px;
    cursor: pointer;
    flex-shrink: 0;
    transition: all 0.2s;
  }
  .copy-btn:hover { background: rgba(255,255,255,0.1); color: var(--text); }
  .copy-btn.copied { color: var(--green); border-color: rgba(0,229,160,0.4); }

  .env-snippet {
    background: rgba(0,0,0,0.35);
    border: 1px solid var(--card-border);
    border-radius: 10px;
    padding: 12px 14px;
    font-size: 12px;
    font-family: 'Courier New', monospace;
    color: #c8b8ff;
    line-height: 1.8;
    margin-bottom: 16px;
  }
  .env-snippet .key { color: #80d4ff; }
  .env-snippet .eq { color: var(--text-muted); }
  .env-snippet .val { color: #a0f0d0; }

  /* Panels fade */
  .panel { display: none; }
  .panel.active { display: block; animation: fadeIn 0.3s ease; }
  @keyframes fadeIn { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: translateY(0); } }

  /* Divider */
  .divider {
    border: none;
    border-top: 1px solid var(--card-border);
    margin: 20px 0;
  }

  /* Footer */
  .footer {
    text-align: center;
    margin-top: 20px;
    font-size: 12px;
    color: rgba(255,255,255,0.2);
  }
</style>
</head>
<body>
<div class="wrapper">

  <div class="header">
    <div class="logo">✈️</div>
    <h1>Telegram MCP Login</h1>
    <p>Authenticate your account to enable the MCP server</p>
  </div>

  <!-- Step indicators -->
  <div class="steps" id="stepIndicator">
    <div class="step-dot active" id="s1">1</div>
    <div class="step-line" id="l1"></div>
    <div class="step-dot" id="s2">2</div>
    <div class="step-line" id="l2"></div>
    <div class="step-dot" id="s3">3</div>
    <div class="step-line" id="l3"></div>
    <div class="step-dot" id="s4">✓</div>
  </div>

  <div class="card">

    <!-- Error box (shared) -->
    <div class="error-box hidden" id="errorBox">
      <span>⚠️</span>
      <span id="errorText"></span>
    </div>

    <!-- Panel 1: API Credentials -->
    <div class="panel active" id="panelCredentials">
      <div class="card-title">API Credentials</div>
      <div class="card-subtitle">
        Get your API ID and Hash from
        <a href="https://my.telegram.org/apps" target="_blank">my.telegram.org/apps</a>.
        Log in with your phone, go to <em>API development tools</em>, and create an app.
      </div>
      <div class="field">
        <label>API ID</label>
        <input type="text" id="apiId" placeholder="12345678" autocomplete="off">
        <div class="hint">A numeric ID (e.g. 12345678)</div>
      </div>
      <div class="field">
        <label>API Hash</label>
        <input type="text" id="apiHash" placeholder="abcdef0123456789abcdef0123456789" autocomplete="off">
        <div class="hint">32-character hex string</div>
      </div>
      <div class="field">
        <label>Session Name <span style="font-weight:400;text-transform:none;letter-spacing:0;">(optional)</span></label>
        <input type="text" id="sessionName" placeholder="agent_session" value="agent_session" autocomplete="off">
        <div class="hint">Filename for the .session file saved in store/telegram/</div>
      </div>
      <button class="btn btn-primary" id="btnCredentials" onclick="submitCredentials()">
        Continue →
      </button>
    </div>

    <!-- Panel 2: Phone Number -->
    <div class="panel" id="panelPhone">
      <div class="card-title">Phone Number</div>
      <div class="card-subtitle">
        Enter the phone number linked to your Telegram account. Telegram will send you a verification code.
      </div>
      <div class="field">
        <label>Phone Number</label>
        <input type="tel" id="phoneNumber" placeholder="+919876543210" autocomplete="off">
        <div class="hint">Include country code (e.g. +91 for India)</div>
      </div>
      <button class="btn btn-primary" id="btnPhone" onclick="submitPhone()">
        Send Code →
      </button>
      <button class="btn btn-ghost" style="margin-top:8px" onclick="goBack('credentials')">← Back</button>
    </div>

    <!-- Panel 3: OTP Code -->
    <div class="panel" id="panelCode">
      <div class="card-title">Verification Code</div>
      <div class="card-subtitle" id="codeSubtitle">
        A code was sent to your Telegram app. Enter it below.
      </div>
      <div class="info-box">
        📱 Check your <strong>Telegram app</strong> — you should receive a message from <strong>Telegram</strong> with a 5-digit code.
      </div>
      <div class="field">
        <label>Verification Code</label>
        <input type="text" id="otpCode" placeholder="12345" maxlength="10" autocomplete="one-time-code" style="font-size:22px;letter-spacing:6px;text-align:center;">
      </div>
      <button class="btn btn-primary" id="btnCode" onclick="submitCode()">
        Verify →
      </button>
      <button class="btn btn-ghost" style="margin-top:8px" onclick="goBack('phone')">← Resend / Back</button>
    </div>

    <!-- Panel 4: 2FA Password -->
    <div class="panel" id="panel2fa">
      <div class="card-title">Two-Factor Authentication</div>
      <div class="card-subtitle">
        Your account has 2FA enabled. Enter your cloud password to continue.
      </div>
      <div class="field">
        <label>Cloud Password</label>
        <input type="password" id="twoFaPass" placeholder="••••••••" autocomplete="current-password">
      </div>
      <button class="btn btn-primary" id="btn2fa" onclick="submit2fa()">
        Authenticate →
      </button>
    </div>

    <!-- Panel Done: Success -->
    <div class="panel" id="panelDone">
      <div style="text-align:center;">
        <div class="success-icon">✅</div>
        <div class="card-title" style="margin-bottom:6px;">Logged In Successfully!</div>
        <div class="card-subtitle" style="margin-bottom:24px;">Your session has been saved. The MCP server is ready to use.</div>
      </div>

      <div class="account-card" id="accountCard">
        <div class="account-row"><span>Name</span><span id="accName">—</span></div>
        <div class="account-row"><span>Username</span><span id="accUsername">—</span></div>
        <div class="account-row"><span>Phone</span><span id="accPhone">—</span></div>
        <div class="account-row"><span>User ID</span><span id="accId">—</span></div>
      </div>

      <div class="session-block">
        <label>Session File Saved</label>
        <div class="session-string" id="sessionPath" style="color:#c8b8ff; font-size:12px;"></div>
      </div>

      <div class="session-block">
        <label>Session String (for .env / Docker)</label>
        <div class="session-string-wrap">
          <div class="session-string" id="sessionString"></div>
          <button class="copy-btn" id="copyBtn" onclick="copySession()">Copy</button>
        </div>
      </div>

      <hr class="divider">
      <div style="font-size:12px;color:var(--text-muted);margin-bottom:10px;font-weight:600;text-transform:uppercase;letter-spacing:0.06em;">Add to your .env file</div>
      <div class="env-snippet" id="envSnippet"></div>

      <button class="btn btn-ghost" onclick="window.close()">Close Window</button>
    </div>

  </div>

  <div class="footer">Running on localhost:""" + str(PORT) + """ · Session stored locally</div>
</div>

<script>
const $ = id => document.getElementById(id);

let currentStep = 'credentials';
const steps = ['credentials', 'phone', 'code', '2fa', 'done'];

function showError(msg) {
  $('errorBox').classList.remove('hidden');
  $('errorText').textContent = msg;
}
function clearError() {
  $('errorBox').classList.add('hidden');
  $('errorText').textContent = '';
}

function setLoading(btnId, loading) {
  const btn = $(btnId);
  if (loading) {
    btn.disabled = true;
    btn.innerHTML = '<div class="spinner"></div> Please wait...';
  } else {
    btn.disabled = false;
  }
}

function showPanel(name) {
  document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
  $('panel' + name.charAt(0).toUpperCase() + name.slice(1)).classList.add('active');
  clearError();

  // Update step dots
  const stepMap = { credentials: 0, phone: 1, code: 2, '2fa': 2, done: 3 };
  const idx = stepMap[name] ?? 0;
  for (let i = 1; i <= 4; i++) {
    const dot = $('s' + i);
    if (i - 1 < idx) { dot.className = 'step-dot done'; dot.textContent = '✓'; }
    else if (i - 1 === idx) { dot.className = 'step-dot active'; dot.textContent = i <= 3 ? i : '✓'; }
    else { dot.className = 'step-dot'; dot.textContent = i <= 3 ? i : '✓'; }
  }
  for (let i = 1; i <= 3; i++) {
    $('l' + i).className = 'step-line' + (i - 1 < idx ? ' done' : '');
  }
}

function goBack(panel) {
  showPanel(panel);
}

async function api(endpoint, body) {
  const res = await fetch(endpoint, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body)
  });
  return res.json();
}

async function submitCredentials() {
  clearError();
  const apiId = $('apiId').value.trim();
  const apiHash = $('apiHash').value.trim();
  const sessionName = $('sessionName').value.trim() || 'agent_session';

  if (!apiId || !apiHash) { showError('API ID and API Hash are both required.'); return; }
  if (!/^\\d+$/.test(apiId)) { showError('API ID must be a number only.'); return; }
  if (!/^[a-f0-9]{32}$/.test(apiHash)) { showError('API Hash must be a 32-character hex string.'); return; }

  setLoading('btnCredentials', true);
  const r = await api('/action/connect', { api_id: apiId, api_hash: apiHash, session_name: sessionName });
  setLoading('btnCredentials', false);

  if (r.ok) {
    if (r.already_authorized) {
      populateSuccess(r);
      showPanel('done');
    } else {
      showPanel('phone');
    }
  } else {
    showError(r.error || 'Failed to connect.');
    $('btnCredentials').innerHTML = 'Continue →';
  }
}

async function submitPhone() {
  clearError();
  const phone = $('phoneNumber').value.trim();
  if (!phone) { showError('Phone number is required.'); return; }
  if (!phone.startsWith('+')) { showError('Phone number must start with + and country code (e.g. +91).'); return; }

  setLoading('btnPhone', true);
  const r = await api('/action/send-code', { phone });
  setLoading('btnPhone', false);

  if (r.ok) {
    $('codeSubtitle').textContent = `A verification code was sent to ${phone} via Telegram.`;
    showPanel('code');
    setTimeout(() => $('otpCode').focus(), 300);
  } else {
    showError(r.error || 'Failed to send code.');
    $('btnPhone').innerHTML = 'Send Code →';
  }
}

async function submitCode() {
  clearError();
  const code = $('otpCode').value.trim().replace(/\\s/g,'');
  if (!code) { showError('Please enter the verification code.'); return; }

  setLoading('btnCode', true);
  const r = await api('/action/verify-code', { code });
  setLoading('btnCode', false);

  if (r.ok) {
    if (r.next === '2fa') {
      showPanel('2fa');
      setTimeout(() => $('twoFaPass').focus(), 300);
    } else {
      populateSuccess(r);
      showPanel('done');
    }
  } else {
    showError(r.error || 'Invalid code. Please try again.');
    $('btnCode').innerHTML = 'Verify →';
  }
}

async function submit2fa() {
  clearError();
  const pw = $('twoFaPass').value;
  if (!pw) { showError('Password is required.'); return; }

  setLoading('btn2fa', true);
  const r = await api('/action/verify-2fa', { password: pw });
  setLoading('btn2fa', false);

  if (r.ok) {
    populateSuccess(r);
    showPanel('done');
  } else {
    showError(r.error || 'Incorrect password.');
    $('btn2fa').innerHTML = 'Authenticate →';
  }
}

function populateSuccess(r) {
  const info = r.account || {};
  $('accName').textContent = info.name || '—';
  $('accUsername').textContent = info.username || '—';
  $('accPhone').textContent = info.phone || '—';
  $('accId').textContent = info.id || '—';
  $('sessionPath').textContent = r.session_path || '—';
  $('sessionString').textContent = r.session_string || '—';

  const sn = r.session_string || '';
  $('envSnippet').innerHTML =
    `<span class="key">TELEGRAM_API_ID</span><span class="eq">=</span><span class="val">${r.api_id || ''}</span>\\n` +
    `<span class="key">TELEGRAM_API_HASH</span><span class="eq">=</span><span class="val">${r.api_hash || ''}</span>\\n` +
    `<span class="key">TELEGRAM_SESSION_STRING</span><span class="eq">=</span><span class="val">${sn.slice(0,30)}...</span>`;
}

function copySession() {
  const text = $('sessionString').textContent;
  navigator.clipboard.writeText(text).then(() => {
    const btn = $('copyBtn');
    btn.textContent = '✓ Copied';
    btn.classList.add('copied');
    setTimeout(() => { btn.textContent = 'Copy'; btn.classList.remove('copied'); }, 2500);
  });
}

// Auto-focus first field
setTimeout(() => $('apiId').focus(), 400);
</script>
</body>
</html>
"""

# ─── HTTP Handler ─────────────────────────────────────────────────────────────
class Handler(BaseHTTPRequestHandler):

    def log_message(self, format, *args):
        pass  # Suppress server logs

    def send_json(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", len(body))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/login"):
            body = HTML.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", len(body))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length)) if length else {}
        path = urlparse(self.path).path

        try:
            if path == "/action/connect":
                self._handle_connect(body)
            elif path == "/action/send-code":
                self._handle_send_code(body)
            elif path == "/action/verify-code":
                self._handle_verify_code(body)
            elif path == "/action/verify-2fa":
                self._handle_verify_2fa(body)
            else:
                self.send_json({"ok": False, "error": "Unknown endpoint"}, 404)
        except Exception as e:
            self.send_json({"ok": False, "error": str(e)})

    def _handle_connect(self, body):
        api_id = body.get("api_id", "").strip()
        api_hash = body.get("api_hash", "").strip()
        session_name = body.get("session_name", "agent_session").strip() or "agent_session"

        with state_lock:
            state["api_id"] = api_id
            state["api_hash"] = api_hash
            state["account_name"] = session_name
            state["error"] = None

        try:
            client, session_path = run_async(_connect(api_id, api_hash, session_name))
            with state_lock:
                state["client"] = client
                state["session_path"] = session_path

            already_auth = run_async(client.is_user_authorized())
            if already_auth:
                session_str = run_async(_get_session_string(client))
                account_info = run_async(_get_me(client))
                with state_lock:
                    state["session_string"] = session_str
                    state["account_info"] = account_info
                self.send_json({
                    "ok": True,
                    "already_authorized": True,
                    "session_string": session_str,
                    "session_path": session_path + ".session",
                    "account": account_info,
                    "api_id": api_id,
                    "api_hash": api_hash,
                })
            else:
                self.send_json({"ok": True, "already_authorized": False})
        except Exception as e:
            self.send_json({"ok": False, "error": str(e)})

    def _handle_send_code(self, body):
        phone = body.get("phone", "").strip()
        with state_lock:
            client = state.get("client")

        if not client:
            self.send_json({"ok": False, "error": "Not connected yet. Go back to step 1."})
            return
        try:
            phone_code_hash = run_async(_send_code(client, phone))
            with state_lock:
                state["phone"] = phone
                state["phone_code_hash"] = phone_code_hash
            self.send_json({"ok": True})
        except Exception as e:
            self.send_json({"ok": False, "error": str(e)})

    def _handle_verify_code(self, body):
        code = body.get("code", "").strip()
        with state_lock:
            client = state.get("client")
            phone = state.get("phone")
            phone_code_hash = state.get("phone_code_hash")

        if not all([client, phone, phone_code_hash]):
            self.send_json({"ok": False, "error": "Session state lost. Please start over."})
            return
        try:
            result = run_async(_sign_in(client, phone, code, phone_code_hash))
            if result == "2fa":
                self.send_json({"ok": True, "next": "2fa"})
            else:
                self._finalize()
        except Exception as e:
            self.send_json({"ok": False, "error": str(e)})

    def _handle_verify_2fa(self, body):
        password = body.get("password", "")
        with state_lock:
            client = state.get("client")

        if not client:
            self.send_json({"ok": False, "error": "Session state lost. Please start over."})
            return
        try:
            run_async(_sign_in_2fa(client, password))
            self._finalize()
        except Exception as e:
            self.send_json({"ok": False, "error": str(e)})

    def _finalize(self):
        with state_lock:
            client = state.get("client")
            session_path = state.get("session_path", "")
            api_id = state.get("api_id", "")
            api_hash = state.get("api_hash", "")

        session_str = run_async(_get_session_string(client))
        account_info = run_async(_get_me(client))

        with state_lock:
            state["session_string"] = session_str
            state["account_info"] = account_info

        self.send_json({
            "ok": True,
            "next": "done",
            "session_string": session_str,
            "session_path": (session_path + ".session") if session_path else "",
            "account": account_info,
            "api_id": api_id,
            "api_hash": api_hash,
        })

# ─── Entry point ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    url = f"http://localhost:{PORT}"
    server = HTTPServer(("127.0.0.1", PORT), Handler)

    print()
    print("  ╔══════════════════════════════════════════════╗")
    print("  ║     Telegram MCP Server — Login UI           ║")
    print(f"  ║     Open: {url:<35}║")
    print("  ║     Press Ctrl+C to stop                     ║")
    print("  ╚══════════════════════════════════════════════╝")
    print()

    threading.Timer(1.2, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Stopped.")
        server.shutdown()
