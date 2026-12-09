'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const vm = require('node:vm');
const crypto = require('node:crypto');
const { fileURLToPath } = require('node:url');

const inst = require('../install');
const mainMod = require('../src/agy-chat-file-reveal');
const helpers = require('../src/reveal-renderer');

const sha = (b) => crypto.createHash('sha256').update(b).digest('hex');

/** Build a minimal synthetic app.asar with optional extra files and unpacked entries. */
function makeAsar(entries) {
  const header = { files: {} };
  const parts = [];
  let off = 0;
  for (const [rel, spec] of Object.entries(entries)) {
    const segs = rel.split('/');
    let node = header;
    for (let i = 0; i < segs.length - 1; i++) {
      node.files[segs[i]] = node.files[segs[i]] || { files: {} };
      node = node.files[segs[i]];
    }
    const name = segs[segs.length - 1];
    if (spec && spec.unpacked) {
      node.files[name] = { size: spec.size || 10, unpacked: true };
    } else {
      const buf = Buffer.isBuffer(spec) ? spec : Buffer.from(String(spec), 'utf8');
      node.files[name] = { size: buf.length, offset: String(off), integrity: inst.integrityOf(buf) };
      off += buf.length;
      parts.push(buf);
    }
  }
  const json = Buffer.from(JSON.stringify(header), 'utf8');
  const pad = (4 - (json.length % 4)) % 4;
  const payload = 4 + json.length + pad;
  const head = Buffer.alloc(16);
  head.writeUInt32LE(4, 0);
  head.writeUInt32LE(payload + 4, 4);
  head.writeUInt32LE(payload, 8);
  head.writeUInt32LE(json.length, 12);
  return Buffer.concat([head, json, Buffer.alloc(pad), ...parts]);
}

function makeFakeExe(tmpDir, integrityEnabled) {
  const sentinel = Buffer.from('dL7pKGdnNz796PbbjQWNKmHXBZaB9tsX', 'utf8');
  const wire = Buffer.from([1, 6, 48, 48, 48, 48, integrityEnabled ? 49 : 48, 48]);
  const exe = path.join(tmpDir, process.platform === 'win32' ? 'Antigravity.exe' : 'antigravity');
  fs.writeFileSync(exe, Buffer.concat([Buffer.from('ELF'), sentinel, wire, Buffer.from('END')]));
  return exe;
}

const SAMPLE_UTILS = [
  'function openHub(win, url, options) {',
  '    const skipBootstrapMint = Boolean(options && options.partition);',
  '    // --- agy-net-pill injection start ---',
  '    try { require("./agy-net-pill").install(win); } catch (e) { }',
  '    // --- agy-net-pill injection end ---',
  '    void loadHubWindowUrl(win, url, { skipBootstrapMint });',
  '    return win;',
  '}',
  '',
].join('\n');

test('installer: apply, idempotence, coexistence uninstall, and byte-exact restore', () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'agy-reveal-test-'));
  const res = path.join(tmp, 'resources');
  fs.mkdirSync(res, { recursive: true });
  const asarPath = path.join(res, 'app.asar');
  const exe = makeFakeExe(tmp, false);
  const stateHome = path.join(tmp, 'state');
  const prevEnv = process.env.AGY_CHAT_FILE_REVEAL_HOME;
  process.env.AGY_CHAT_FILE_REVEAL_HOME = stateHome;

  try {
    const origBuf = makeAsar({
      'dist/utils.js': SAMPLE_UTILS,
      'dist/other.js': 'module.exports = { ok: 1 };\n',
      'dist/native.node': { unpacked: true, size: 42 },
    });
    fs.writeFileSync(asarPath, origBuf);
    const origSha = sha(origBuf);

    // Apply
    assert.equal(inst.cmdApply(asarPath, { exe }), 0);
    const afterApply = inst.readAsar(fs.readFileSync(asarPath));
    const patchedUtils = inst.readFileFrom(afterApply, inst.UTILS).toString('utf8');
    assert.ok(patchedUtils.includes(inst.MARK_BEGIN));
    assert.ok(patchedUtils.includes('agy-net-pill injection start'));
    assert.ok(inst.readFileFrom(afterApply, inst.MAIN_FILE));
    assert.ok(inst.readFileFrom(afterApply, inst.RENDERER_FILE));
    assert.equal(inst.readFileFrom(afterApply, 'dist/other.js').toString('utf8'), 'module.exports = { ok: 1 };\n');
    // Unpacked entry preserved
    assert.equal(afterApply.header.files.dist.files['native.node'].unpacked, true);

    // Idempotent second apply
    const shaAfterFirst = sha(fs.readFileSync(asarPath));
    assert.equal(inst.cmdApply(asarPath, { exe }), 0);
    assert.equal(sha(fs.readFileSync(asarPath)), shaAfterFirst);

    // Precision uninstall preserves sibling patch (agy-net-pill)
    assert.equal(inst.cmdUninstall(asarPath), 0);
    const afterUninstall = inst.readAsar(fs.readFileSync(asarPath));
    const unpatchedUtils = inst.readFileFrom(afterUninstall, inst.UTILS).toString('utf8');
    assert.equal(unpatchedUtils.includes(inst.MARK_BEGIN), false);
    assert.equal(unpatchedUtils.includes('agy-net-pill injection start'), true);
    assert.equal(inst.readFileFrom(afterUninstall, inst.MAIN_FILE), null);
    assert.equal(inst.readFileFrom(afterUninstall, inst.RENDERER_FILE), null);

    // Re-apply and test --restore (byte-for-byte original)
    assert.equal(inst.cmdApply(asarPath, { exe }), 0);
    assert.equal(inst.cmdRestore(asarPath), 0);
    assert.equal(sha(fs.readFileSync(asarPath)), origSha);
  } finally {
    if (prevEnv === undefined) delete process.env.AGY_CHAT_FILE_REVEAL_HOME;
    else process.env.AGY_CHAT_FILE_REVEAL_HOME = prevEnv;
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});

test('installer: refuses when anchor is missing, duplicated, or integrity fuse is enabled', () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'agy-reveal-refuse-'));
  const res = path.join(tmp, 'resources');
  fs.mkdirSync(res, { recursive: true });
  const asarPath = path.join(res, 'app.asar');
  const prevEnv = process.env.AGY_CHAT_FILE_REVEAL_HOME;
  process.env.AGY_CHAT_FILE_REVEAL_HOME = path.join(tmp, 'state');

  try {
    // Missing anchor
    fs.writeFileSync(asarPath, makeAsar({ 'dist/utils.js': 'function nope() {}\n' }));
    assert.equal(inst.cmdApply(asarPath, { exe: makeFakeExe(tmp, false) }), 2);

    // Duplicate anchor
    fs.writeFileSync(asarPath, makeAsar({ 'dist/utils.js': inst.ANCHOR + '\n' + inst.ANCHOR + '\n' }));
    assert.equal(inst.cmdApply(asarPath, { exe: makeFakeExe(tmp, false) }), 2);

    // Enabled fuse
    fs.writeFileSync(asarPath, makeAsar({ 'dist/utils.js': SAMPLE_UTILS }));
    assert.equal(inst.cmdApply(asarPath, { exe: makeFakeExe(tmp, true) }), 2);
  } finally {
    if (prevEnv === undefined) delete process.env.AGY_CHAT_FILE_REVEAL_HOME;
    else process.env.AGY_CHAT_FILE_REVEAL_HOME = prevEnv;
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});

test('main-process hook: injects only into local 127.0.0.1 Hub windows and re-injects on load', () => {
  const events = {};
  const executed = [];
  const fakeWin = {
    webContents: {
      getURL: () => 'http://127.0.0.1:43123/chat',
      isDestroyed: () => false,
      executeJavaScript: (code) => { executed.push(code); return Promise.resolve(true); },
      on: (ev, fn) => { events[ev] = fn; },
    },
    on: () => {},
  };
  mainMod.install(fakeWin, { rendererSource: '/* test-renderer */' });
  assert.equal(executed.length, 1);
  events['did-finish-load']();
  assert.equal(executed.length, 2);

  // External URL must never be injected
  const extExecuted = [];
  const extWin = {
    webContents: {
      getURL: () => 'https://example.com/page',
      isDestroyed: () => false,
      executeJavaScript: (code) => { extExecuted.push(code); return Promise.resolve(true); },
      on: () => {},
    },
    on: () => {},
  };
  mainMod.install(extWin, { rendererSource: '/* test-renderer */' });
  assert.equal(extExecuted.length, 0);
});

test('renderer helpers: parseFileUri and toFileUri round-trip POSIX, special chars, and Windows paths', () => {
  assert.equal(helpers.parseFileUri('file:///tmp/demo/foo%20bar.js#L10-L20'), '/tmp/demo/foo bar.js');
  assert.equal(helpers.parseFileUri('file:///tmp/demo/a%23b.ts?tab=1'), '/tmp/demo/a#b.ts');
  assert.equal(helpers.parseFileUri('file:///C:/Demo/My%20File.md'), 'C:/Demo/My File.md');

  const posixUri = helpers.toFileUri('/tmp/demo/foo bar/a#b.js');
  assert.equal(posixUri, 'file:///tmp/demo/foo%20bar/a%23b.js');
  // Must round-trip through Node's actual url.fileURLToPath (used by Antigravity main process)
  if (process.platform !== 'win32') {
    assert.equal(fileURLToPath(posixUri), '/tmp/demo/foo bar/a#b.js');
  }

  const winUri = helpers.toFileUri('C:\\Demo\\My File.ts');
  assert.equal(winUri, 'file:///C:/Demo/My%20File.ts');
});

test('renderer helpers: extracts paths from anchors, DOM attrs, React Fiber, and relative+workspace without false positives', () => {
  // Layer 1: file:// anchor
  const anchor = {
    nodeType: 1, tagName: 'A',
    getAttribute: (k) => (k === 'href' ? 'file:///tmp/project/src/index.js#L5' : null),
    closest: (sel) => (sel === 'a[href^="file://"]' ? anchor : null),
  };
  const textNode = { nodeType: 3, parentElement: anchor };
  const r1 = helpers.extractFromElement(textNode);
  assert.equal(r1.absPath, '/tmp/project/src/index.js');
  assert.equal(r1.fileUri, 'file:///tmp/project/src/index.js');

  // Layer 2: DOM data-file-path attribute
  const chip = {
    nodeType: 1, tagName: 'DIV',
    getAttribute: (k) => (k === 'data-file-path' ? '/tmp/project/README.md' : null),
    closest: () => null,
  };
  const r2 = helpers.extractFromElement(chip);
  assert.equal(r2.absPath, '/tmp/project/README.md');

  // Layer 3: React Fiber edited-file card showing only basename in DOM
  const editedCard = {
    nodeType: 1, tagName: 'BUTTON', textContent: 'install.js',
    getAttribute: () => null,
    closest: () => null,
    __reactFiber$abc: {
      memoizedProps: {
        file: { absolutePath: '/tmp/project/modules/install.js' },
      },
      return: {
        memoizedProps: { workspacePath: '/tmp/project' },
      },
    },
  };
  const r3 = helpers.extractFromElement(editedCard);
  assert.equal(r3.absPath, '/tmp/project/modules/install.js');
  assert.equal(r3.relPath, 'modules/install.js');

  // Layer 4: Relative path chip resolved via ancestor workspace root
  const parentContainer = {
    nodeType: 1, tagName: 'DIV',
    getAttribute: () => null,
    __reactFiber$root: { memoizedProps: { workspaceUri: 'file:///tmp/project' } },
  };
  const relBtn = {
    nodeType: 1, tagName: 'BUTTON', textContent: 'src/app.ts',
    getAttribute: () => null,
    closest: () => null,
    parentElement: parentContainer,
  };
  const r4 = helpers.extractFromElement(relBtn);
  assert.equal(r4.absPath, '/tmp/project/src/app.ts');
  assert.equal(r4.relPath, 'src/app.ts');

  // Anti-false-positive: ordinary prose inside a workspace container must return null
  const prose = {
    nodeType: 1, tagName: 'P', textContent: 'This is a normal chat paragraph.',
    getAttribute: () => null,
    closest: () => null,
    parentElement: parentContainer,
  };
  assert.equal(helpers.extractFromElement(prose), null);

  // Anti-false-positive: slash command "/plan" is not a filesystem path
  const slashCmd = {
    nodeType: 1, tagName: 'CODE', textContent: '/plan',
    getAttribute: () => null,
    closest: () => null,
    parentElement: parentContainer,
  };
  assert.equal(helpers.extractFromElement(slashCmd), null);
});

test('renderer E2E: contextmenu opens native menu, calls revealInFilePicker, respects defaultPrevented, and supports Alt+Right-Click', async () => {
  const listeners = { capture: [], bubble: [] };
  const menuCalls = [];
  const revealCalls = [];
  const src = fs.readFileSync(path.join(__dirname, '../src/reveal-renderer.js'), 'utf8');

  const sandbox = {
    document: {
      documentElement: { lang: 'zh-CN' },
      addEventListener: (ev, fn, cap) => { if (ev === 'contextmenu') listeners[cap ? 'capture' : 'bubble'].push(fn); },
      removeEventListener: (ev, fn, cap) => {
        if (ev !== 'contextmenu') return;
        const arr = listeners[cap ? 'capture' : 'bubble'];
        const i = arr.indexOf(fn);
        if (i >= 0) arr.splice(i, 1);
      },
    },
    navigator: { language: 'zh-CN', clipboard: { writeText: () => Promise.resolve() } },
    window: {
      getSelection: () => ({ toString: () => '' }),
      electronNative: {
        showContextMenu: (items) => { menuCalls.push(items); return Promise.resolve('agy-reveal:open'); },
        revealInFilePicker: (uri) => { revealCalls.push(uri); return Promise.resolve(); },
      },
    },
    Promise,
  };
  sandbox.window.document = sandbox.document;
  vm.runInNewContext(src, sandbox);
  // Idempotent second run must not add duplicate listeners
  vm.runInNewContext(src, sandbox);
  assert.equal(listeners.bubble.length, 1);
  assert.equal(listeners.capture.length, 1);

  const fileEl = {
    nodeType: 1, tagName: 'DIV',
    getAttribute: (k) => (k === 'data-file-path' ? '/tmp/demo/file.js' : null),
    closest: () => null,
  };

  // Normal right-click on file element
  let prevented = false;
  listeners.bubble[0]({ target: fileEl, defaultPrevented: false, altKey: false, preventDefault: () => { prevented = true; } });
  await new Promise((r) => setImmediate(r));
  assert.equal(prevented, true);
  assert.equal(menuCalls.length, 1);
  assert.equal(menuCalls[0][0].label, '在文件管理器中打开');
  assert.deepEqual(revealCalls, ['file:///tmp/demo/file.js']);

  // Already defaultPrevented without Alt -> do not hijack host menu
  listeners.bubble[0]({ target: fileEl, defaultPrevented: true, altKey: false, preventDefault: () => {} });
  await new Promise((r) => setImmediate(r));
  assert.equal(menuCalls.length, 1);

  // Alt + Right-Click -> capture phase forces file menu
  let stopped = false;
  listeners.capture[0]({
    target: fileEl, defaultPrevented: false, altKey: true,
    preventDefault: () => {}, stopPropagation: () => { stopped = true; },
  });
  await new Promise((r) => setImmediate(r));
  assert.equal(stopped, true);
  assert.equal(menuCalls.length, 2);
});
