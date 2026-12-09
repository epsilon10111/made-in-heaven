/* agy-chat-file-reveal - renderer part. Evaluated inside the Antigravity main window by the main-process hook.
 *
 * Adds a native right-click context menu ("Reveal in File Manager" / "Copy Full Path") for edited files,
 * diff file headers, and `file://` links inside the chat window.
 *
 * Design principles:
 * - Zero new IPC, zero preload edits, zero polling timers, zero DOM mutations.
 * - Reuses `window.electronNative.showContextMenu` and `window.electronNative.revealInFilePicker`.
 * - Bubble-phase listener respects existing custom context menus (`e.defaultPrevented`); holding Alt while
 *   right-clicking (`Alt + Right-Click`) forces the file menu even on elements that call `preventDefault()`.
 * - Strict anti-false-positive guards: workspace root fields are never treated as target files, only used to
 *   resolve relative paths on file-like elements.
 */
(function () {
  'use strict';

  var VERSION = 1;
  var GLOBAL_KEY = '__agyChatFileReveal';

  var PATH_ATTRS = ['data-uri', 'data-file-uri', 'data-absolute-path', 'data-file-path', 'data-path', 'data-target-file', 'data-file', 'title', 'aria-label'];
  var FILE_KEYS = [
    'absoluteUri', 'fileUri', 'uri', 'absolutePath', 'absPath', 'fullPath',
    'filePath', 'targetFile', 'targetPath', 'sourcePath', 'destinationPath',
    'path', 'href', 'url', 'relativePath', 'relPath', 'filename', 'fileName',
  ];
  var NESTED_KEYS = [
    'file', 'fileInfo', 'diff', 'fileDiff', 'edit', 'item', 'entry',
    'artifact', 'step', 'payload', 'data', 'metadata', 'change',
    'modifiedFile', 'createdFile', 'replacement', 'target', 'resource',
  ];
  var WORKSPACE_KEYS = [
    'workspacePath', 'workspaceUri', 'workspaceRoot', 'workspaceDir',
    'projectRoot', 'projectPath', 'repoRoot', 'rootPath', 'rootUri', 'cwd',
  ];
  var INTERACTIVE_TAGS = { A: 1, BUTTON: 1 };
  var WELL_KNOWN_FILENAMES = {
    Makefile: 1, Dockerfile: 1, Jenkinsfile: 1, Vagrantfile: 1, Procfile: 1,
    LICENSE: 1, README: 1, CHANGELOG: 1, '.gitignore': 1, '.env': 1, '.editorconfig': 1,
  };

  function safeDecodeURIComponent(s) {
    try { return decodeURIComponent(s); } catch (e) { return s; }
  }

  /** Parse a `file://` URI into a local filesystem path, stripping `#L...` / `?query`. */
  function parseFileUri(raw) {
    if (typeof raw !== 'string') return null;
    var s = raw.trim();
    if (!/^file:\/\//i.test(s)) return null;
    s = s.replace(/[?#][\s\S]*$/, '');
    var rest = s.slice(7); // strip "file://"
    // file://localhost/foo -> /foo
    if (/^localhost\//i.test(rest)) rest = rest.slice(9);
    // Reject remote UNC hosts other than empty/localhost unless Windows UNC like file://server/share
    if (!rest.startsWith('/')) {
      // e.g. file://C:/foo -> C:/foo
      if (/^[A-Za-z]:[\\/]/.test(rest)) return safeDecodeURIComponent(rest);
      return null;
    }
    var decoded = safeDecodeURIComponent(rest);
    // Windows drive path: /C:/demo/... -> C:/demo/...
    if (/^\/[A-Za-z]:[\\/]/.test(decoded)) return decoded.slice(1);
    return decoded;
  }

  /** Convert a local absolute filesystem path to a valid `file://` URI accepted by Node's `url.fileURLToPath`. */
  function toFileUri(absPath) {
    if (typeof absPath !== 'string') return null;
    var p = absPath.trim();
    if (!p) return null;
    var isWin = /^[A-Za-z]:[\\/]/.test(p);
    var normalized = isWin ? '/' + p.replace(/\\/g, '/') : p;
    if (!normalized.startsWith('/')) return null;
    var encoded = normalized.split('/').map(function (seg, idx) {
      if (idx === 1 && isWin && /^[A-Za-z]:$/.test(seg)) return seg;
      return encodeURIComponent(seg);
    }).join('/');
    return 'file://' + encoded;
  }

  function isAbsoluteLocalPath(s) {
    if (typeof s !== 'string') return false;
    var t = s.trim();
    if (!t || t.length > 512 || /[\r\n\t]/.test(t)) return false;
    if (/^[a-z][a-z0-9+.-]*:\/\//i.test(t)) return false; // URL, not raw path
    if (/^[A-Za-z]:[\\/][^\\/:*?"<>|]/.test(t)) return true;
    if (t.startsWith('/') && !t.startsWith('//') && t.length > 2) {
      // Must have at least 2 segments like /dir/file (avoid lone "/foo" slash commands like "/plan")
      var parts = t.split('/').filter(Boolean);
      if (parts.length < 2) return false;
      // Reject prose-like strings with lots of spaces and no file extension
      var spaces = (t.match(/ /g) || []).length;
      if (spaces > 4) return false;
      return true;
    }
    return false;
  }

  function stripLineSuffix(s) {
    if (typeof s !== 'string') return '';
    // Strip :123, :123:45, #L10, #L10-L20
    return s.trim().replace(/#L?\d+(?:-L?\d+)?$/i, '').replace(/:\d+(?::\d+)?$/, '');
  }

  function isLikelyRelativePath(s) {
    if (typeof s !== 'string') return false;
    var t = stripLineSuffix(s);
    if (!t || t.length > 260 || /[\r\n\t]/.test(t)) return false;
    if (t.startsWith('/') || /^[A-Za-z]:[\\/]/.test(t) || /^[a-z][a-z0-9+.-]*:\/\//i.test(t)) return false;
    if (t.indexOf('..') >= 0) return false;
    if ((t.match(/ /g) || []).length > 3) return false;
    // Either contains a path separator with sane segments, or looks like a filename with extension
    if (t.indexOf('/') >= 0 || t.indexOf('\\') >= 0) {
      var segs = t.split(/[\\/]/).filter(Boolean);
      if (segs.length < 2) return false;
      var base = segs[segs.length - 1];
      return /^[A-Za-z0-9._@+-]+$/.test(base);
    }
    if (WELL_KNOWN_FILENAMES[t]) return true;
    return /^[A-Za-z0-9._-]+\.[A-Za-z0-9]{1,10}$/.test(t);
  }

  function normalizeCandidate(raw) {
    if (typeof raw !== 'string') return null;
    var s = raw.trim();
    if (!s || s.length > 600 || /[\r\n]/.test(s)) return null;
    if (/^file:\/\//i.test(s)) {
      var fromUri = parseFileUri(s);
      return fromUri ? { abs: fromUri, rel: null } : null;
    }
    var cleaned = stripLineSuffix(s);
    if (isAbsoluteLocalPath(cleaned)) return { abs: cleaned, rel: null };
    if (isLikelyRelativePath(cleaned)) return { abs: null, rel: cleaned.replace(/\\/g, '/') };
    return null;
  }

  function joinRootAndRel(root, rel) {
    if (!root || !rel) return null;
    var cleanRel = rel.replace(/^\.\/+/, '').replace(/^\/+/, '');
    if (!cleanRel) return null;
    if (/^[A-Za-z]:[\\/]/.test(root)) {
      var winRoot = root.replace(/[\\/]+$/, '');
      return winRoot + '\\' + cleanRel.replace(/\//g, '\\');
    }
    return root.replace(/\/+$/, '') + '/' + cleanRel;
  }

  function toRelativePath(absPath, roots) {
    if (!absPath || !roots || !roots.length) return null;
    var normAbs = absPath.replace(/\\/g, '/');
    for (var i = 0; i < roots.length; i++) {
      var normRoot = roots[i].replace(/\\/g, '/').replace(/\/+$/, '');
      if (normRoot && normAbs.startsWith(normRoot + '/')) {
        return normAbs.slice(normRoot.length + 1);
      }
    }
    return null;
  }

  function collectWorkspaceRoot(val, roots) {
    if (typeof val !== 'string') return;
    var p = /^file:\/\//i.test(val.trim()) ? parseFileUri(val) : stripLineSuffix(val);
    if (p && isAbsoluteLocalPath(p) && roots.indexOf(p) < 0) roots.push(p);
  }

  function scanObjectForPath(obj, depth, result, roots, seen) {
    if (!obj || typeof obj !== 'object' || depth > 2) return;
    if (seen.indexOf(obj) >= 0) return;
    seen.push(obj);

    // Collect workspace roots (never used as target file directly)
    for (var w = 0; w < WORKSPACE_KEYS.length; w++) {
      var wk = WORKSPACE_KEYS[w];
      if (typeof obj[wk] === 'string') collectWorkspaceRoot(obj[wk], roots);
    }

    // Check direct file path keys
    for (var i = 0; i < FILE_KEYS.length; i++) {
      var k = FILE_KEYS[i];
      var v = obj[k];
      if (typeof v === 'string') {
        var c = normalizeCandidate(v);
        if (c) {
          if (c.abs && !result.abs) result.abs = c.abs;
          if (c.rel && !result.rel) result.rel = c.rel;
        }
      } else if (v && typeof v === 'object' && typeof v.fsPath === 'string') {
        var c2 = normalizeCandidate(v.fsPath);
        if (c2 && c2.abs && !result.abs) result.abs = c2.abs;
      } else if (v && typeof v === 'object' && typeof v.path === 'string') {
        var c3 = normalizeCandidate(v.path);
        if (c3) {
          if (c3.abs && !result.abs) result.abs = c3.abs;
          if (c3.rel && !result.rel) result.rel = c3.rel;
        }
      }
    }

    if (result.abs) return;

    // Descend into known nested containers
    for (var n = 0; n < NESTED_KEYS.length; n++) {
      var nk = NESTED_KEYS[n];
      if (obj[nk] && typeof obj[nk] === 'object') {
        scanObjectForPath(obj[nk], depth + 1, result, roots, seen);
        if (result.abs) return;
      }
    }
  }

  function getReactFiberAndProps(el) {
    var out = { fiber: null, props: null };
    if (!el || typeof el !== 'object') return out;
    try {
      var keys = Object.keys(el);
      for (var i = 0; i < keys.length; i++) {
        var k = keys[i];
        if (!out.fiber && (k.indexOf('__reactFiber$') === 0 || k.indexOf('__reactInternalInstance$') === 0)) {
          out.fiber = el[k];
        } else if (!out.props && k.indexOf('__reactProps$') === 0) {
          out.props = el[k];
        }
      }
    } catch (e) { /* ignore */ }
    return out;
  }

  function isInteractiveFileNode(el) {
    if (!el || !el.tagName) return false;
    if (INTERACTIVE_TAGS[el.tagName]) return true;
    var role = el.getAttribute && el.getAttribute('role');
    return role === 'button' || role === 'link' || role === 'listitem' || role === 'treeitem';
  }

  function isLargeMessageContainer(el) {
    if (!el || !el.tagName) return false;
    if (el.tagName === 'ARTICLE' || el.tagName === 'MAIN' || el.tagName === 'BODY' || el.tagName === 'HTML') return true;
    if (el.getAttribute && (el.getAttribute('data-message-id') || el.getAttribute('data-conversation-id'))) return true;
    return false;
  }

  /** Walk from event target upward to extract a local file path (and workspace root if available). */
  function extractFromElement(startEl) {
    if (!startEl) return null;
    var el = startEl.nodeType === 3 ? startEl.parentElement : startEl;
    if (!el) return null;

    var result = { abs: null, rel: null, source: null };
    var roots = [];
    var seen = [];

    // Layer 1: closest explicit file:// anchor
    try {
      if (typeof el.closest === 'function') {
        var anchor = el.closest('a[href^="file://"]');
        if (anchor) {
          var href = anchor.getAttribute('href');
          var parsed = parseFileUri(href);
          if (parsed) {
            result.abs = parsed;
            result.source = 'anchor-file-uri';
          }
        }
      }
    } catch (e) { /* ignore */ }

    // Walk up at most 6 DOM ancestors for attributes, React props/fiber, and interactive file text
    var cur = el;
    var steps = 0;
    while (cur && steps < 6) {
      if (steps > 0 && isLargeMessageContainer(cur)) break;

      // Layer 2: explicit DOM attributes
      if (typeof cur.getAttribute === 'function') {
        for (var a = 0; a < PATH_ATTRS.length; a++) {
          var attrVal = cur.getAttribute(PATH_ATTRS[a]);
          if (!attrVal) continue;
          var cand = normalizeCandidate(attrVal);
          if (cand) {
            if (cand.abs && !result.abs) { result.abs = cand.abs; result.source = 'attr:' + PATH_ATTRS[a]; }
            if (cand.rel && !result.rel) { result.rel = cand.rel; }
          }
        }
      }

      // Layer 3: React props and nearby Fiber ancestors
      var rf = getReactFiberAndProps(cur);
      if (rf.props) scanObjectForPath(rf.props, 0, result, roots, seen);
      var fiber = rf.fiber;
      var fSteps = 0;
      while (fiber && fSteps < 6) {
        if (fiber.memoizedProps) scanObjectForPath(fiber.memoizedProps, 0, result, roots, seen);
        if (result.abs && roots.length > 0) break;
        fiber = fiber.return;
        fSteps++;
      }

      // Layer 4: single-line path text inside an interactive file chip/button/code node
      if (!result.abs && !result.rel && (isInteractiveFileNode(cur) || cur.tagName === 'CODE')) {
        var txt = (cur.textContent || '').trim();
        if (txt && txt.length <= 260 && txt.indexOf('\n') < 0) {
          var tc = normalizeCandidate(txt);
          if (tc) {
            if (tc.abs) { result.abs = tc.abs; result.source = 'text-abs'; }
            else if (tc.rel && (tc.rel.indexOf('/') >= 0 || isInteractiveFileNode(cur))) {
              result.rel = tc.rel;
              result.source = 'text-rel';
            }
          }
        }
      }

      if (result.abs && roots.length > 0) break;
      cur = cur.parentElement;
      steps++;
    }

    // If we have a relative path (or want a relative label) but no workspace root yet, scan higher fibers for workspace root ONLY
    if ((result.rel && !result.abs) || (result.abs && !result.rel && roots.length === 0)) {
      var probe = cur;
      var wSteps = 0;
      while (probe && wSteps < 14 && roots.length === 0) {
        var prf = getReactFiberAndProps(probe);
        var pf = prf.fiber;
        var pfSteps = 0;
        while (pf && pfSteps < 20 && roots.length === 0) {
          var mp = pf.memoizedProps;
          if (mp && typeof mp === 'object') {
            for (var wk = 0; wk < WORKSPACE_KEYS.length; wk++) {
              if (typeof mp[WORKSPACE_KEYS[wk]] === 'string') collectWorkspaceRoot(mp[WORKSPACE_KEYS[wk]], roots);
            }
          }
          pf = pf.return;
          pfSteps++;
        }
        probe = probe.parentElement;
        wSteps++;
      }
    }

    if (!result.abs && result.rel && roots.length > 0) {
      result.abs = joinRootAndRel(roots[0], result.rel);
      result.source = result.source || 'rel+workspace';
    }
    if (!result.abs) return null;

    var fileUri = toFileUri(result.abs);
    if (!fileUri) return null;

    var relPath = result.rel || toRelativePath(result.abs, roots);
    return {
      absPath: result.abs,
      relPath: relPath || null,
      fileUri: fileUri,
      source: result.source || 'fiber',
    };
  }

  function isZhLocale() {
    try {
      var lang = (document.documentElement && document.documentElement.lang) ||
        (typeof navigator !== 'undefined' && navigator.language) || '';
      return /^zh/i.test(lang);
    } catch (e) { return false; }
  }

  function buildMenuItems(info, selectedText, zh) {
    var items = [
      { id: 'agy-reveal:open', label: zh ? '在文件管理器中打开' : 'Reveal in File Manager' },
      { type: 'separator' },
      { id: 'agy-reveal:copy-abs', label: zh ? '复制绝对路径' : 'Copy Full Path' },
    ];
    if (info && info.relPath && info.relPath !== info.absPath) {
      items.push({ id: 'agy-reveal:copy-rel', label: zh ? '复制相对路径' : 'Copy Relative Path' });
    }
    if (selectedText) {
      items.push({ type: 'separator' });
      items.push({ id: 'agy-reveal:copy-sel', label: zh ? '复制选中内容' : 'Copy' });
    }
    return items;
  }

  function copyText(text) {
    try {
      if (navigator && navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
        var p = navigator.clipboard.writeText(text);
        if (p && typeof p.catch === 'function') p.catch(function () {});
        return;
      }
    } catch (e) { /* fall through */ }
    try {
      var ta = document.createElement('textarea');
      ta.value = text;
      ta.style.cssText = 'position:fixed;left:-9999px;top:-9999px;opacity:0';
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      document.body.removeChild(ta);
    } catch (e) { /* ignore */ }
  }

  function getSelectedText() {
    try {
      var sel = window.getSelection && window.getSelection();
      return sel ? String(sel.toString() || '').trim() : '';
    } catch (e) { return ''; }
  }

  function openMenuFor(info, selectedText) {
    var api = typeof window !== 'undefined' && window.electronNative;
    if (!api || typeof api.showContextMenu !== 'function' || typeof api.revealInFilePicker !== 'function') return false;
    var items = buildMenuItems(info, selectedText, isZhLocale());
    try {
      Promise.resolve(api.showContextMenu(items)).then(function (choice) {
        if (choice === 'agy-reveal:open') {
          try { Promise.resolve(api.revealInFilePicker(info.fileUri)).catch(function () {}); } catch (e) { /* ignore */ }
        } else if (choice === 'agy-reveal:copy-abs') {
          copyText(info.absPath);
        } else if (choice === 'agy-reveal:copy-rel' && info.relPath) {
          copyText(info.relPath);
        } else if (choice === 'agy-reveal:copy-sel' && selectedText) {
          copyText(selectedText);
        }
      }).catch(function () {});
      return true;
    } catch (e) {
      return false;
    }
  }

  var helpers = {
    parseFileUri: parseFileUri,
    toFileUri: toFileUri,
    isAbsoluteLocalPath: isAbsoluteLocalPath,
    isLikelyRelativePath: isLikelyRelativePath,
    normalizeCandidate: normalizeCandidate,
    joinRootAndRel: joinRootAndRel,
    extractFromElement: extractFromElement,
    buildMenuItems: buildMenuItems,
  };

  // Support direct require() in Node unit tests without touching DOM
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = helpers;
  }

  if (typeof window === 'undefined' || typeof document === 'undefined') return;

  try {
    if (window[GLOBAL_KEY] && window[GLOBAL_KEY].version === VERSION) return true;
    if (window[GLOBAL_KEY] && typeof window[GLOBAL_KEY].dispose === 'function') {
      try { window[GLOBAL_KEY].dispose(); } catch (e) { /* ignore */ }
    }

    var handleCapture = function (e) {
      try {
        if (!e || !e.altKey) return; // Capture override only when holding Alt
        var info = extractFromElement(e.target);
        if (!info) return;
        e.preventDefault();
        e.stopPropagation();
        openMenuFor(info, getSelectedText());
      } catch (err) { /* ignore */ }
    };

    var handleBubble = function (e) {
      try {
        if (!e || e.defaultPrevented || e.altKey) return;
        var info = extractFromElement(e.target);
        if (!info) return;
        e.preventDefault();
        openMenuFor(info, getSelectedText());
      } catch (err) { /* ignore */ }
    };

    document.addEventListener('contextmenu', handleCapture, true);
    document.addEventListener('contextmenu', handleBubble, false);

    window[GLOBAL_KEY] = {
      version: VERSION,
      _helpers: helpers,
      dispose: function () {
        try { document.removeEventListener('contextmenu', handleCapture, true); } catch (e) { /* ignore */ }
        try { document.removeEventListener('contextmenu', handleBubble, false); } catch (e) { /* ignore */ }
      },
    };
    return true;
  } catch (e) {
    return false;
  }
})();
