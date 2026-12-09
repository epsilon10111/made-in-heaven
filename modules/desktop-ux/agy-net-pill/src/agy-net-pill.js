'use strict';
/* agy-net-pill - main-process part. Loaded by one guarded line in the host's dist/utils.js:
 *     try { require("./agy-net-pill").install(win); } catch (e) { }
 *
 * Every public function swallows its own errors: nothing in here may ever reach, delay or crash the host app.
 * It reads one small file written by agy-guardian (~/.local/state/agy-net-guardian/status.json), keeps a whitelist
 * of fields, and pushes them into the page with webContents.executeJavaScript. No IPC channel, no preload change,
 * no HTTP port, no network access, no write outside the host's own memory.
 */
const fs = require('fs');
const os = require('os');
const path = require('path');

const POLL_MS = 3000;
const STALE_MS = 60000;
const MAX_BYTES = 8192;
const WHITELIST = ['selected', 'level', 'reason', 'latency_ms', 'healthy', 'total', 'shunned', 'verified', 'ts'];

function statusPath() {
  if (process.env.AGY_GUARDIAN_HOME) return path.join(process.env.AGY_GUARDIAN_HOME, 'status.json');
  if (process.platform === 'darwin') return path.join(os.homedir(), 'Library', 'Application Support', 'agy-net-guardian', 'status.json');
  if (process.platform === 'win32') return path.join(process.env.LOCALAPPDATA || os.homedir(), 'agy-net-guardian', 'status.json');
  const state = process.env.XDG_STATE_HOME || path.join(os.homedir(), '.local', 'state');
  return path.join(state, 'agy-net-guardian', 'status.json');
}

function pick(doc) {
  const out = {};
  for (const k of WHITELIST) if (doc && Object.prototype.hasOwnProperty.call(doc, k)) out[k] = doc[k];
  return out;
}

async function readStatus(file, staleMs) {
  try {
    const st = await fs.promises.stat(file);
    if (!st.isFile() || st.size > MAX_BYTES) return null;
    const maxAge = typeof staleMs === 'number' && staleMs > 0 ? staleMs : STALE_MS;
    if (Date.now() - st.mtimeMs > maxAge) return null;
    return pick(JSON.parse(await fs.promises.readFile(file, 'utf8')));
  } catch (e) {
    return null;
  }
}

function hubContents(win) {
  try {
    const utils = require('./utils');
    if (typeof utils.getHubWebContents === 'function') {
      const wc = utils.getHubWebContents(win);
      if (wc && !(wc.isDestroyed && wc.isDestroyed())) return wc;
    }
  } catch (e) { /* fall through */ }
  try {
    if (win && win.webContents && !(win.webContents.isDestroyed && win.webContents.isDestroyed())) return win.webContents;
  } catch (e) { /* ignore */ }
  return null;
}

function isLocalHub(wc) {
  try { return /^https?:\/\/127\.0\.0\.1:\d+\//.test(wc.getURL()); } catch (e) { return false; }
}

function install(win, options) {
  try {
    const opts = options || {};
    const file = opts.file || statusPath();
    const rendererSource = opts.rendererSource || fs.readFileSync(path.join(__dirname, 'agy-net-pill-renderer.js'), 'utf8');
    const state = { timer: null, wc: null, injectedWc: null, closed: false, lastJson: '' };

    const run = (wc, code) => {
      try {
        const p = wc.executeJavaScript(code, true);
        if (p && typeof p.catch === 'function') p.catch(() => {});
      } catch (e) { /* ignore */ }
    };

    const ensureRenderer = (force) => {
      const wc = hubContents(win);
      if (!wc || !isLocalHub(wc)) return null;
      if (!force && state.injectedWc === wc) return wc;
      state.wc = wc;
      state.injectedWc = wc;
      run(wc, rendererSource);                       // idempotent in the page: a second run only re-attaches
      return wc;
    };

    const tick = async () => {
      try {
        if (state.closed) return;
        const wc = state.wc && !(state.wc.isDestroyed && state.wc.isDestroyed()) ? state.wc : hubContents(win);
        if (!wc || !isLocalHub(wc)) return;
        if (state.injectedWc !== wc) ensureRenderer(true);
        const doc = await readStatus(file, opts.staleMs);
        const json = JSON.stringify(doc);              // an object (or null) - never a string built from file text
        if (json === state.lastJson) return;
        run(wc, 'window.__agyNetPill&&window.__agyNetPill.update(' + json + ')');
        state.lastJson = json;
      } catch (e) { /* ignore */ }
    };

    const start = () => {
      try {
        if (state.timer || state.closed) return;
        ensureRenderer(true);
        state.timer = setInterval(tick, opts.pollMs || POLL_MS);
        if (state.timer && state.timer.unref) state.timer.unref();
        void tick();
      } catch (e) { /* ignore */ }
    };

    const wc0 = hubContents(win);
    if (wc0 && wc0.on) {
      const reinject = () => {
        try {
          state.injectedWc = null;
          state.lastJson = '';
          ensureRenderer(true);
          void tick();
        } catch (e) { /* ignore */ }
      };
      wc0.on('dom-ready', reinject);
      wc0.on('did-finish-load', reinject);
      wc0.on('did-navigate', reinject);
      wc0.on('did-navigate-in-page', () => {
        try {
          const wc = hubContents(win);
          if (wc && isLocalHub(wc)) ensureRenderer(false);
        } catch (e) { /* ignore */ }
      });
    }
    if (win && win.on) {
      win.on('focus', () => { try { ensureRenderer(false); } catch (e) { /* ignore */ } });
      win.on('closed', () => {
        state.closed = true;
        if (state.timer) { clearInterval(state.timer); state.timer = null; }
      });
    }
    start();
    return { stop: () => { state.closed = true; if (state.timer) clearInterval(state.timer); }, _state: state };
  } catch (e) {
    return null;
  }
}

module.exports = { install, statusPath, readStatus, pick, WHITELIST };
