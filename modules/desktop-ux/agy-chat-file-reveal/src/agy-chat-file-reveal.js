'use strict';
/* agy-chat-file-reveal - main-process part. Loaded by one guarded line in the host's dist/utils.js:
 *     try { require("./agy-chat-file-reveal").install(win); } catch (e) { }
 *
 * Every public function swallows its own errors: nothing in here may ever reach, delay or crash the host app.
 * It injects a small event-driven renderer script into local Antigravity Hub windows only. The renderer reuses
 * Antigravity's built-in `window.electronNative.showContextMenu` and `window.electronNative.revealInFilePicker`
 * APIs — zero new IPC channels, zero preload changes, zero polling timers, zero network access.
 */
const fs = require('fs');
const path = require('path');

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
    const rendererSource = opts.rendererSource || fs.readFileSync(path.join(__dirname, 'agy-chat-file-reveal-renderer.js'), 'utf8');
    const state = { wc: null, injectedWc: null, closed: false };

    const run = (wc, code) => {
      try {
        const p = wc.executeJavaScript(code, true);
        if (p && typeof p.catch === 'function') p.catch(() => {});
      } catch (e) { /* ignore */ }
    };

    const ensureRenderer = (force) => {
      if (state.closed) return null;
      const wc = hubContents(win);
      if (!wc || !isLocalHub(wc)) return null;
      if (!force && state.injectedWc === wc) return wc;
      state.wc = wc;
      state.injectedWc = wc;
      run(wc, rendererSource);
      return wc;
    };

    const wc0 = hubContents(win);
    if (wc0 && wc0.on) {
      const reinject = () => {
        try {
          state.injectedWc = null;
          ensureRenderer(true);
        } catch (e) { /* ignore */ }
      };
      wc0.on('dom-ready', reinject);
      wc0.on('did-finish-load', reinject);
      wc0.on('did-navigate', reinject);
      wc0.on('did-navigate-in-page', () => {
        try { ensureRenderer(false); } catch (e) { /* ignore */ }
      });
    }
    if (win && win.on) {
      win.on('focus', () => { try { ensureRenderer(false); } catch (e) { /* ignore */ } });
      win.on('closed', () => { state.closed = true; });
    }
    ensureRenderer(true);
    return { stop: () => { state.closed = true; }, _state: state };
  } catch (e) {
    return null;
  }
}

module.exports = { install, hubContents, isLocalHub };
