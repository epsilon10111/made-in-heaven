/* agy-net-pill - renderer part. Evaluated inside the Antigravity main window by the main-process hook.
 *
 * Draws one small capsule in the title bar that shows the proxy exit Antigravity is using right now.
 * Idempotent (a second evaluation only re-attaches), never throws into the host, and owns exactly one DOM node
 * (`#agy-net-pill`, closed styling in its own Shadow DOM). It never reads page data and makes no network request:
 * the main process pushes a small, whitelisted object through `window.__agyNetPill.update(...)`.
 */
(function () {
  'use strict';
  try {
    if (window.__agyNetPill && window.__agyNetPill.version === 2) { window.__agyNetPill.mount(); return true; }
    if (window.__agyNetPill && typeof window.__agyNetPill.dispose === 'function') {
      try { window.__agyNetPill.dispose(); } catch (e) { /* ignore */ }
    }

    var HOST_ID = 'agy-net-pill';
    var TITLEBAR = '[class*="@container/titlebar"]';
    var STALE_MS = 65000;          // generous buffer over guardian probe cycle; main process also enforces mtime staleness
    var state = null;              // last whitelisted status object pushed by the main process
    var receivedAt = 0;
    var host = null, shadow = null, root = null, dot = null, label = null, sub = null;
    var scheduled = 0, observer = null, isFloating = false, lastTheme = '';

    var CSS = [
      ':host{all:initial;display:inline-flex;align-items:center;-webkit-app-region:no-drag;margin:0 6px;flex-shrink:0;contain:layout style}',
      '.pill{box-sizing:border-box;display:inline-flex;align-items:center;gap:5px;max-width:190px;padding:2px 8px;border-radius:999px;',
      'font:500 11px/1.2 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;white-space:nowrap;cursor:default;',
      'color:var(--agy-fg,#c8c8d0);background:var(--agy-bg,rgba(255,255,255,.06));border:1px solid var(--agy-bd,rgba(255,255,255,.12));',
      'overflow:hidden;position:relative;-webkit-app-region:no-drag}',
      '.pill:hover{color:var(--agy-fg-hover,#ececef);border-color:var(--agy-bd-hover,rgba(255,255,255,.22))}',
      '.dot{width:7px;height:7px;border-radius:50%;flex-shrink:0;background:#8a8a94}',
      '.name{overflow:hidden;text-overflow:ellipsis;min-width:0}',
      '.lat{opacity:.7;font:500 10px/1 ui-monospace,SFMono-Regular,Consolas,monospace;font-variant-numeric:tabular-nums;min-width:5.5ch;text-align:right;flex-shrink:0}',
      '.pill.ok{color:#52c41a;background:rgba(82,196,26,.12);border-color:rgba(82,196,26,.28)}',
      '.pill.ok .dot{background:#52c41a}',
      '.pill.warn{color:#faad14;background:rgba(250,173,20,.12);border-color:rgba(250,173,20,.28)}',
      '.pill.warn .dot{background:#faad14}',
      '.pill.bad{color:#ff4d4f;background:rgba(255,77,79,.14);border-color:rgba(255,77,79,.32)}',
      '.pill.bad .dot{background:#ff4d4f}',
      '.pill.off{opacity:.7}',
      ':host([data-theme="light"]) .pill.ok{color:#389e0d}',
      ':host([data-theme="light"]) .pill.warn{color:#d48806}',
      ':host([data-theme="light"]) .pill.bad{color:#cf1322}',
      '.tip{position:absolute;display:none}',
    ].join('');

    var REASONS = {
      'local-network': '本机网络不通：所有节点探测都失败',
      'no-eligible-exit': '没有可用出口（新连接被拒绝）',
      'paused': '已因地区拒绝暂停，运行 agy-guardian resume',
      'exit-cooling': '当前出口刚被拒绝，正在切换',
      'probing': '正在探测出口',
    };

    function safeNum(v) { return typeof v === 'number' && isFinite(v) ? v : null; }

    function whitelist(x) {
      if (!x || typeof x !== 'object') return null;
      var s = typeof x.selected === 'string' ? x.selected.slice(0, 40) : null;
      var lvl = x.level === 'ok' || x.level === 'warn' || x.level === 'bad' ? x.level : 'warn';
      return {
        selected: s, level: lvl, reason: typeof x.reason === 'string' ? x.reason.slice(0, 40) : '',
        latency: safeNum(x.latency_ms), healthy: safeNum(x.healthy), total: safeNum(x.total),
        shunned: safeNum(x.shunned), verified: x.verified === true, ts: safeNum(x.ts),
      };
    }

    function hostTheme() {
      try {
        var bg = getComputedStyle(document.documentElement).getPropertyValue('--vscode-titleBar-activeBackground') ||
          getComputedStyle(document.body).backgroundColor || '';
        var m = /rgba?\((\d+)[,\s]+(\d+)[,\s]+(\d+)/.exec(bg) || /#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})/i.exec(bg);
        if (!m) return 'dark';
        var r = m[0].charAt(0) === '#' ? parseInt(m[1], 16) : +m[1], g = m[0].charAt(0) === '#' ? parseInt(m[2], 16) : +m[2],
          b = m[0].charAt(0) === '#' ? parseInt(m[3], 16) : +m[3];
        return (0.299 * r + 0.587 * g + 0.114 * b) > 150 ? 'light' : 'dark';
      } catch (e) { return 'dark'; }
    }

    function build() {
      host = document.createElement('div');
      host.id = HOST_ID;
      shadow = host.attachShadow({ mode: 'closed' });
      var style = document.createElement('style');
      style.textContent = CSS;
      root = document.createElement('div');
      root.className = 'pill off';
      dot = document.createElement('span'); dot.className = 'dot';
      label = document.createElement('span'); label.className = 'name';
      sub = document.createElement('span'); sub.className = 'lat';
      root.appendChild(dot); root.appendChild(label); root.appendChild(sub);
      shadow.appendChild(style); shadow.appendChild(root);
      // never let a click here steal focus from the editor pane (same guard the context meter uses)
      host.addEventListener('mousedown', function (e) { e.preventDefault(); e.stopPropagation(); });
    }

    function render(checkTheme) {
      if (!root) return;
      var fresh = state && receivedAt && (Date.now() - receivedAt) < STALE_MS;
      var s = fresh ? state : null;
      var cls = 'pill', text, subtext = '', subDisplay = 'none', subVis = '', title;
      if (!s) {
        cls += ' off';
        text = '代理守护未运行';
        title = '没有收到 agy-guardian 的状态。检查：systemctl --user status agy-guardian';
      } else {
        cls += ' ' + s.level;
        text = s.selected || (s.level === 'bad' ? '无出口' : '—');
        if (s.selected) {
          subDisplay = '';
          if (s.latency != null) {
            subtext = Math.round(s.latency) + ' ms';
          } else {
            // keep latency slot width reserved while selected so titlebar flex layout never jitters
            subtext = '—';
            subVis = 'hidden';
          }
        }
        var parts = [];
        if (s.selected) parts.push('当前出口：' + s.selected + (s.verified ? '（已验证可生成）' : ''));
        if (s.healthy != null && s.total != null) parts.push('健康节点 ' + s.healthy + '/' + s.total);
        if (s.shunned) parts.push('地区被拒而屏蔽 ' + s.shunned + ' 个');
        if (s.reason && REASONS[s.reason]) parts.push(REASONS[s.reason]);
        title = parts.join('\n');
      }
      if (root.className !== cls) root.className = cls;
      if (label.textContent !== text) label.textContent = text;
      if (sub.textContent !== subtext) sub.textContent = subtext;
      if (sub.style.display !== subDisplay) sub.style.display = subDisplay;
      if (sub.style.visibility !== subVis) sub.style.visibility = subVis;
      if (root.title !== title) root.title = title;
      if (checkTheme || !lastTheme) {
        var nextTheme = hostTheme();
        if (nextTheme !== lastTheme) {
          lastTheme = nextTheme;
          host.setAttribute('data-theme', nextTheme);
        }
      }
    }

    function hasOpenIdeAnchor(container) {
      try {
        if (!container || typeof container.querySelectorAll !== 'function') return false;
        var btns = container.querySelectorAll('button, a, [role="button"]');
        for (var i = 0; i < btns.length; i++) {
          var txt = (btns[i].textContent || '').trim();
          if (txt === 'Open IDE' || txt === '打开 IDE' || txt.indexOf('Open IDE') >= 0 || txt.indexOf('打开 IDE') >= 0) return true;
        }
      } catch (e) { /* ignore */ }
      return false;
    }

    function findTarget() {
      var bars = document.querySelectorAll(TITLEBAR);
      var bestBar = null, bestTop = Infinity, bestRight = -Infinity;
      for (var i = 0; i < bars.length; i++) {
        var bar = bars[i];
        if (!bar || !bar.getBoundingClientRect) continue;
        var rect = bar.getBoundingClientRect();
        if (rect.width < 200 || rect.height < 12) continue;
        var top = isFinite(rect.top) ? rect.top : 0;
        var rightEdge = isFinite(rect.right) ? rect.right : rect.width;
        // match Antigravity multi-pane top-rightmost titlebar selection
        if (!bestBar || top < bestTop - 4 || (Math.abs(top - bestTop) <= 4 && rightEdge > bestRight)) {
          bestBar = bar; bestTop = top; bestRight = rightEdge;
        }
      }
      if (!bestBar) return null;
      var right = bestBar.querySelector(':scope > div.shrink-0:last-child') ||
        bestBar.querySelector(':scope > div.shrink-0') || bestBar.lastElementChild;
      if (right && right === bestBar.firstElementChild && bestBar.lastElementChild && bestBar.lastElementChild !== right) {
        right = bestBar.lastElementChild;
      }
      return right && right !== host ? { bar: bestBar, right: right } : null;
    }

    function mount() {
      try {
        if (!host) build();
        var t = findTarget();
        if (t) {
          var meter = document.getElementById('ag-context-meter');
          var meterInBar = !!(meter && meter.parentElement &&
            meter.parentElement !== document.body && meter.parentElement !== document.documentElement &&
            typeof t.bar.contains === 'function' && t.bar.contains(meter));
          var parent = meterInBar ? meter.parentElement : t.right;
          // Once already docked in the right parent container, never reorder siblings — avoids DOM ping-pong with context-viewer
          if (host.parentElement !== parent) {
            var ref = null;
            if (meterInBar) {
              // When context-viewer has an Open IDE anchor it stays before that button, so placing pill before meter is stable.
              // Without an Open IDE anchor, context-viewer claims firstElementChild, so placing pill right after meter is stable.
              ref = hasOpenIdeAnchor(parent) ? meter : meter.nextElementSibling;
            } else {
              ref = parent.firstElementChild;
            }
            if (ref && ref !== host) parent.insertBefore(host, ref); else parent.appendChild(host);
          }
          if (host.style.cssText) host.style.cssText = '';
          isFloating = false;
        } else if (!host.isConnected) {
          // no title bar on this page (e.g. before React mounts or a full-screen view): float at top right, clear of window buttons
          var off = 8, top = 6;
          try {
            var r = navigator.windowControlsOverlay && navigator.windowControlsOverlay.getTitlebarAreaRect &&
              navigator.windowControlsOverlay.getTitlebarAreaRect();
            if (r && r.width) off = Math.max(8, window.innerWidth - (r.x + r.width) + 8);
          } catch (e) { /* optional API */ }
          var css = 'position:fixed;top:' + top + 'px;right:' + (off + 120) + 'px;z-index:2147483000';
          if (host.style.cssText !== css) host.style.cssText = css;
          document.body.appendChild(host);
          isFloating = true;
        }
        render(true);
      } catch (e) { /* the host must never be affected */ }
    }

    function schedule() {
      if (scheduled) return;
      scheduled = setTimeout(function () { scheduled = 0; mount(); }, 120);
    }

    function start() {
      mount();
      try {
        observer = new MutationObserver(function (muts) {
          // Only re-run mount when detached or waiting to dock from floating fallback;
          // never thrash the titlebar on unrelated sibling updates (e.g. context-viewer badge ticks).
          if (!host || !host.isConnected || isFloating) {
            for (var i = 0; i < muts.length; i++) {
              var m = muts[i];
              if (m.target === host || (host && host.contains && host.contains(m.target))) continue;
              schedule();
              return;
            }
          }
        });
        observer.observe(document.body, { childList: true, subtree: true });
      } catch (e) { /* optional */ }
      setInterval(function () {
        if (!host || !host.isConnected || isFloating) {
          mount();
        } else if (state && receivedAt && (Date.now() - receivedAt) >= STALE_MS) {
          render(false);
        }
      }, 4000);
    }

    window.__agyNetPill = {
      version: 2,
      mount: mount,
      update: function (x) { try { state = whitelist(x); receivedAt = Date.now(); render(false); } catch (e) { /* ignore */ } },
      dispose: function () {
        try { if (observer) observer.disconnect(); if (host && host.remove) host.remove(); } catch (e) { /* ignore */ }
        delete window.__agyNetPill;
      },
    };
    if (document.body) start(); else document.addEventListener('DOMContentLoaded', start, { once: true });
    return true;
  } catch (e) {
    return false;
  }
})();
