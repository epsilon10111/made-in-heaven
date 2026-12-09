'use strict';
/* Offline tests for agy-net-pill. They build a synthetic app.asar in a temp directory and never touch the real one.
 * Run:  node --test modules/desktop-ux/agy-net-pill/tests/
 */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const crypto = require('crypto');
const vm = require('vm');

const root = path.join(__dirname, '..');
const inst = require(path.join(root, 'install.js'));
const pill = require(path.join(root, 'src', 'agy-net-pill.js'));
const sha = (b) => crypto.createHash('sha256').update(b).digest('hex');

const UTILS_SRC = [
  'const a = 1;',
  'function createWindow(win, url) {',
  '    const skipBootstrapMint = false;',
  '    void loadHubWindowUrl(win, url, { skipBootstrapMint });',
  '    return win;',
  '}',
  'module.exports = { createWindow };',
  '',
].join('\n');

/** A minimal but structurally real asar: packed files, one unpacked entry, nested dirs. */
function makeAsar(dir, files, unpacked = {}) {
  const header = { files: {} };
  const parts = []; let off = 0;
  const put = (rel, data, isUnpacked) => {
    const segs = rel.split('/'); let node = header;
    for (let i = 0; i < segs.length - 1; i++) { node.files[segs[i]] = node.files[segs[i]] || { files: {} }; node = node.files[segs[i]]; }
    if (isUnpacked) { node.files[segs[segs.length - 1]] = { size: data.length, unpacked: true }; return; }
    node.files[segs[segs.length - 1]] = { size: data.length, offset: String(off), integrity: inst.integrityOf(data) };
    off += data.length; parts.push(data);
  };
  for (const [k, v] of Object.entries(files)) put(k, Buffer.from(v), false);
  for (const [k, v] of Object.entries(unpacked)) put(k, Buffer.from(v), true);
  const json = Buffer.from(JSON.stringify(header)); const pad = (4 - (json.length % 4)) % 4; const payload = 4 + json.length + pad;
  const head = Buffer.alloc(16);
  head.writeUInt32LE(4, 0); head.writeUInt32LE(payload + 4, 4); head.writeUInt32LE(payload, 8); head.writeUInt32LE(json.length, 12);
  const p = path.join(dir, 'resources', 'app.asar');
  fs.mkdirSync(path.dirname(p), { recursive: true });
  fs.writeFileSync(p, Buffer.concat([head, json, Buffer.alloc(pad), ...parts]));
  return p;
}

function sandbox() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'agy-pill-test-'));
  process.env.AGY_NET_PILL_HOME = path.join(dir, 'state');
  const asar = makeAsar(dir, { 'package.json': '{"name":"x"}', 'dist/utils.js': UTILS_SRC, 'dist/other.js': 'module.exports=1;\n' }, { 'dist/native.node': 'x' });
  return { dir, asar, done: () => fs.rmSync(dir, { recursive: true, force: true }) };
}

function quiet(fn) {
  const log = console.log, err = console.error; console.log = () => {}; console.error = () => {};
  try { return fn(); } finally { console.log = log; console.error = err; }
}

test('plan mode never writes anything', () => {
  const s = sandbox();
  try {
    const before = sha(fs.readFileSync(s.asar));
    assert.equal(quiet(() => inst.cmdApply === undefined), false);
    const r = inst.plan(s.asar);
    assert.equal(r.ok, true);
    assert.equal(sha(fs.readFileSync(s.asar)), before);
    assert.equal(fs.existsSync(process.env.AGY_NET_PILL_HOME), false);
  } finally { s.done(); }
});

test('patchUtils inserts exactly one guarded block before the unique anchor and is idempotent', () => {
  const r = inst.patchUtils(UTILS_SRC);
  assert.equal(r.changed, true);
  assert.equal(r.src.split(inst.MARK_BEGIN).length - 1, 1);
  assert.ok(r.src.indexOf(inst.MARK_BEGIN) < r.src.indexOf(inst.ANCHOR));
  assert.match(r.src, /try \{ require\("\.\/agy-net-pill"\)\.install\(win\); \} catch \(e\) \{ \}/);
  assert.doesNotThrow(() => new vm.Script(r.src));
  const again = inst.patchUtils(r.src);
  assert.equal(again.changed, false);
  assert.equal(again.src, r.src);
});

test('patchUtils refuses when the anchor is missing or ambiguous', () => {
  assert.equal(inst.patchUtils('nothing here').error, true);
  assert.equal(inst.patchUtils(UTILS_SRC + '\n' + inst.ANCHOR + '\n').error, true);
});

test('unpatchUtils restores the original source byte for byte', () => {
  const r = inst.patchUtils(UTILS_SRC);
  assert.equal(inst.unpatchUtils(r.src), UTILS_SRC);
});

test('apply patches the archive, keeps every other file and the unpacked entry identical, and records the original', () => {
  const s = sandbox();
  try {
    const original = fs.readFileSync(s.asar);
    assert.equal(quiet(() => inst.cmdApply(s.asar, { exe: path.join(s.dir, 'no-binary') })), 0);
    const now = fs.readFileSync(s.asar);
    const a = inst.readAsar(now), o = inst.readAsar(original);
    assert.ok(inst.readFileFrom(a, 'dist/utils.js').toString().includes(inst.MARK_BEGIN));
    assert.ok(inst.readFileFrom(a, inst.MAIN_FILE));
    assert.ok(inst.readFileFrom(a, inst.RENDERER_FILE));
    for (const f of ['package.json', 'dist/other.js']) assert.deepEqual(inst.readFileFrom(a, f), inst.readFileFrom(o, f));
    assert.equal(a.files.find((f) => f.p === 'dist/native.node').e.unpacked, true);
    const m = JSON.parse(fs.readFileSync(path.join(process.env.AGY_NET_PILL_HOME, 'manifest.json'), 'utf8'));
    assert.equal(m.originalSha256, sha(original));
    assert.equal(sha(fs.readFileSync(path.join(process.env.AGY_NET_PILL_HOME, 'app.asar.original'))), sha(original));
    for (const f of a.files.filter((x) => !x.e.unpacked && x.e.integrity)) {            // every stored integrity hash is true
      assert.equal(f.e.integrity.hash, sha(inst.readFileFrom(a, f.p)), f.p);
    }
  } finally { s.done(); }
});

test('apply twice is a no-op, restore returns the exact original bytes, restore twice is harmless', () => {
  const s = sandbox();
  try {
    const original = fs.readFileSync(s.asar);
    quiet(() => inst.cmdApply(s.asar, { exe: path.join(s.dir, 'x') }));
    const patched = sha(fs.readFileSync(s.asar));
    assert.equal(quiet(() => inst.cmdApply(s.asar, { exe: path.join(s.dir, 'x') })), 0);
    assert.equal(sha(fs.readFileSync(s.asar)), patched);
    assert.equal(quiet(() => inst.cmdRestore(s.asar)), 0);
    assert.equal(sha(fs.readFileSync(s.asar)), sha(original));
    assert.equal(quiet(() => inst.cmdRestore(s.asar)), 0);
    assert.equal(sha(fs.readFileSync(s.asar)), sha(original));
  } finally { s.done(); }
});

test('apply updates changed pill scripts in place while preserving the original backup for restore', () => {
  const s = sandbox();
  try {
    const original = fs.readFileSync(s.asar);
    assert.equal(quiet(() => inst.cmdApply(s.asar, { exe: path.join(s.dir, 'x') })), 0);
    // simulate an older pill version already inside app.asar
    const patchedA = inst.readAsar(fs.readFileSync(s.asar));
    const olderOut = inst.rebuild(patchedA, { [inst.RENDERER_FILE]: Buffer.from('/* old v1 */\n', 'utf8') });
    fs.writeFileSync(s.asar, olderOut);
    assert.equal(quiet(() => inst.cmdApply(s.asar, { exe: path.join(s.dir, 'x') })), 0);
    const upgraded = inst.readAsar(fs.readFileSync(s.asar));
    assert.deepEqual(inst.readFileFrom(upgraded, inst.RENDERER_FILE), fs.readFileSync(path.join(root, 'src', 'pill-renderer.js')));
    const m = JSON.parse(fs.readFileSync(path.join(process.env.AGY_NET_PILL_HOME, 'manifest.json'), 'utf8'));
    assert.equal(m.originalSha256, sha(original));
    assert.equal(quiet(() => inst.cmdRestore(s.asar)), 0);
    assert.equal(sha(fs.readFileSync(s.asar)), sha(original));
  } finally { s.done(); }
});

test('restore leaves an archive alone that an app update replaced', () => {
  const s = sandbox();
  try {
    quiet(() => inst.cmdApply(s.asar, { exe: path.join(s.dir, 'x') }));
    const updated = makeAsar(s.dir, { 'dist/utils.js': UTILS_SRC + '// v2\n' });
    const before = sha(fs.readFileSync(updated));
    assert.equal(quiet(() => inst.cmdRestore(updated)), 0);
    assert.equal(sha(fs.readFileSync(updated)), before);
  } finally { s.done(); }
});

test('a failed verification leaves the live archive untouched', () => {
  const s = sandbox();
  try {
    const before = sha(fs.readFileSync(s.asar));
    const bad = makeAsar(path.join(s.dir, 'bad'), { 'dist/utils.js': 'no anchor at all\n' });
    assert.equal(quiet(() => inst.cmdApply(bad, { exe: path.join(s.dir, 'x') })), 2);
    assert.equal(sha(fs.readFileSync(s.asar)), before);
    assert.equal(fs.existsSync(bad + '.agy-net-pill.tmp'), false);
  } finally { s.done(); }
});

test('the installer refuses when the asar-integrity fuse is on', () => {
  const s = sandbox();
  try {
    const exe = path.join(s.dir, 'antigravity');
    const wire = Buffer.from([1, 9, 49, 48, 49, 49, 49, 48, 48, 49, 49, 0]);        // 5th fuse (asar integrity) enabled
    fs.writeFileSync(exe, Buffer.concat([Buffer.from('xx'), Buffer.from('dL7pKGdnNz796PbbjQWNKmHXBZaB9tsX'), wire]));
    assert.deepEqual(inst.integrityFuse(exe), { known: true, asarIntegrity: true, onlyLoadFromAsar: false });
    const before = sha(fs.readFileSync(s.asar));
    assert.equal(quiet(() => inst.cmdApply(s.asar, { exe })), 2);
    assert.equal(sha(fs.readFileSync(s.asar)), before);
  } finally { s.done(); }
});

// ---------------------------------------------------------------- main-process part
test('pick keeps only whitelisted fields and drops everything else', () => {
  const out = pill.pick({ selected: 'N', level: 'ok', latency_ms: 80, secret: 'x', server: '1.2.3.4', path: '/home/u', total: 5 });
  assert.deepEqual(Object.keys(out).sort(), ['latency_ms', 'level', 'selected', 'total']);
});

test('readStatus tolerates a missing, huge, stale or corrupt file and never throws', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'agy-pill-st-'));
  try {
    assert.equal(await pill.readStatus(path.join(dir, 'none.json')), null);
    fs.writeFileSync(path.join(dir, 'bad.json'), '{not json'); assert.equal(await pill.readStatus(path.join(dir, 'bad.json')), null);
    fs.writeFileSync(path.join(dir, 'big.json'), JSON.stringify({ selected: 'x'.repeat(20000) })); assert.equal(await pill.readStatus(path.join(dir, 'big.json')), null);
    const okPath = path.join(dir, 'ok.json');
    fs.writeFileSync(okPath, JSON.stringify({ selected: 'N', level: 'ok', evil: 1 }));
    assert.deepEqual(await pill.readStatus(okPath), { selected: 'N', level: 'ok' });
    const oldTime = new Date(Date.now() - 120000);
    fs.utimesSync(okPath, oldTime, oldTime);
    assert.equal(await pill.readStatus(okPath, 60000), null);
  } finally { fs.rmSync(dir, { recursive: true, force: true }); }
});

test('install never throws, deduplicates unchanged polls, pushes whitelisted objects, and ignores other pages', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'agy-pill-inst-'));
  try {
    const file = path.join(dir, 'status.json');
    fs.writeFileSync(file, JSON.stringify({ selected: 'N', level: 'ok', latency_ms: 80, leak: 'secret' }));
    const calls = [];
    const mk = (url) => ({ getURL: () => url, isDestroyed: () => false, on() {}, executeJavaScript: (c) => { calls.push(c); return Promise.resolve(true); } });
    const winGood = { on() {}, webContents: mk('https://127.0.0.1:41583/app') };
    const h = pill.install(winGood, { file, rendererSource: '/*renderer*/', pollMs: 20 });
    await new Promise((r) => setTimeout(r, 120));
    const updatesBefore = calls.filter((c) => c.includes('__agyNetPill.update'));
    assert.ok(calls.includes('/*renderer*/'));
    assert.equal(updatesBefore.length, 1);                                        // unchanged status.json is not re-pushed every tick
    assert.ok(updatesBefore[0].includes('"selected":"N"') && !updatesBefore[0].includes('leak'));
    fs.writeFileSync(file, JSON.stringify({ selected: 'N', level: 'ok', latency_ms: 95 }));
    await new Promise((r) => setTimeout(r, 60)); h.stop();
    const updatesAfter = calls.filter((c) => c.includes('__agyNetPill.update'));
    assert.equal(updatesAfter.length, 2);                                         // changed status.json triggers exactly one new push
    const otherCalls = [];
    const other = { getURL: () => 'https://example.com/', isDestroyed: () => false, on() {}, executeJavaScript: (c) => { otherCalls.push(c); return Promise.resolve(true); } };
    const winOther = { on() {}, webContents: other };
    const h2 = pill.install(winOther, { file, rendererSource: '/*r*/', pollMs: 20 });
    await new Promise((r) => setTimeout(r, 120)); h2.stop();
    assert.deepEqual(otherCalls, []);                                             // nothing is ever pushed to a non-hub page
    assert.doesNotThrow(() => pill.install(null)); assert.doesNotThrow(() => pill.install({}, { rendererSource: 'x' }));
    const throwing = { on() {}, webContents: { getURL: () => 'https://127.0.0.1:1/', isDestroyed: () => false, on() {}, executeJavaScript() { throw new Error('boom'); } } };
    assert.doesNotThrow(() => { const h3 = pill.install(throwing, { file, rendererSource: 'x', pollMs: 20 }); h3 && h3.stop(); });
  } finally { fs.rmSync(dir, { recursive: true, force: true }); }
});

// ---------------------------------------------------------------- renderer part (tiny DOM stand-in, no jsdom)
function fakeDom() {
  const mk = (tag) => {
    const el = { tagName: tag, children: [], attrs: {}, style: { cssText: '' }, className: '', textContent: '', title: '', listeners: {}, parentElement: null, isConnected: false,
      _insertCount: 0, _setAttrCount: 0,
      appendChild(c) {
        if (c.parentElement) c.parentElement.children = c.parentElement.children.filter((x) => x !== c);
        c.parentElement = el; c.isConnected = true; el.children.push(c); el._insertCount++; return c;
      },
      insertBefore(c, ref) {
        if (c.parentElement) c.parentElement.children = c.parentElement.children.filter((x) => x !== c);
        c.parentElement = el; c.isConnected = true; const i = el.children.indexOf(ref);
        el.children.splice(i < 0 ? el.children.length : i, 0, c); el._insertCount++; return c;
      },
      remove() { if (el.parentElement) el.parentElement.children = el.parentElement.children.filter((x) => x !== el); el.parentElement = null; el.isConnected = false; },
      setAttribute(k, v) { el.attrs[k] = v; el._setAttrCount++; },
      getAttribute(k) { return Object.prototype.hasOwnProperty.call(el.attrs, k) ? el.attrs[k] : null; },
      attachShadow() { const sr = mk('#shadow'); el._shadow = sr; return sr; },
      addEventListener(t, f) { el.listeners[t] = f; },
      contains(n) { return n === el || el.children.some((c) => c.contains(n)); },
      matches() { return false; },
      get firstElementChild() { return el.children[0] || null; }, get lastElementChild() { return el.children[el.children.length - 1] || null; },
      get nextElementSibling() { const p = el.parentElement; if (!p) return null; const i = p.children.indexOf(el); return p.children[i + 1] || null; },
      getBoundingClientRect() { return { width: 900, height: 40, top: 0, right: 900 }; },
      querySelector() { return el._right || null; },
      querySelectorAll() {
        const out = [];
        (function walk(node) { for (const c of node.children) { out.push(c); walk(c); } })(el);
        return out;
      },
    };
    return el;
  };
  const body = mk('body'); body.isConnected = true;
  const bar = mk('div'); const right = mk('div'); bar._right = right; bar.appendChild(mk('div')); bar.appendChild(right); body.appendChild(bar);
  const doc = { body, documentElement: mk('html'), createElement: mk, getElementById: (id) => {
    const all = [body, ...body.querySelectorAll()];
    return all.find((n) => n.id === id) || null;
  }, querySelectorAll: () => (bar.isConnected ? [bar] : []), addEventListener() {} };
  return { doc, bar, right, body, mk };
}

function runRenderer(dom) {
  const timers = [];
  let moCallback = null;
  const win = { document: dom.doc, navigator: {}, innerWidth: 1200 };
  const ctx = vm.createContext({ window: win, document: dom.doc, navigator: win.navigator, getComputedStyle: () => ({ getPropertyValue: () => '#181818', backgroundColor: 'rgb(24,24,24)' }),
    MutationObserver: class { constructor(cb) { moCallback = cb; } observe() {} disconnect() {} },
    setTimeout: (f) => { timers.push(f); return timers.length; }, setInterval: () => 2, Date, Math, isFinite });
  const src = fs.readFileSync(path.join(root, 'src', 'pill-renderer.js'), 'utf8');
  return {
    win, ctx, result: vm.runInContext(src, ctx), src, timers,
    run: () => vm.runInContext(src, ctx),
    triggerMutation: (muts) => { if (moCallback) moCallback(muts); while (timers.length) timers.shift()(); },
  };
}

test('renderer mounts one capsule in the title bar right group, is idempotent, and survives garbage updates', () => {
  const dom = fakeDom(); const r = runRenderer(dom);
  assert.equal(r.result, true);
  assert.ok(r.win.__agyNetPill && r.win.__agyNetPill.version === 2);
  const hostsIn = () => dom.right.children.filter((c) => c.id === 'agy-net-pill').length;
  assert.equal(hostsIn(), 1);
  assert.equal(r.run(), true);                                                     // second evaluation: re-attach only
  assert.equal(hostsIn(), 1);
  assert.doesNotThrow(() => r.win.__agyNetPill.update(null));
  assert.doesNotThrow(() => r.win.__agyNetPill.update({ selected: { evil: 1 }, level: 'nope', latency_ms: 'x' }));
  assert.doesNotThrow(() => r.win.__agyNetPill.update('<img src=x onerror=alert(1)>'));
});

test('renderer shows only text content (no innerHTML) and the stale/no-guardian state', () => {
  const dom = fakeDom(); const r = runRenderer(dom);
  assert.equal(/innerHTML|outerHTML|insertAdjacentHTML|eval\(|new Function/.test(r.src), false);
  const host = dom.right.children.find((c) => c.id === 'agy-net-pill');
  const root = host._shadow.children.find((c) => c.className && c.className.indexOf('pill') >= 0);
  assert.match(root.className, /off/);                                             // nothing received yet
  r.win.__agyNetPill.update({ selected: '<b>N</b>', level: 'ok', latency_ms: 81.6, healthy: 30, total: 41, shunned: 2, verified: true, ts: 1 });
  assert.match(root.className, /ok/);
  const label = root.children.find((c) => c.className === 'name');
  assert.equal(label.textContent, '<b>N</b>');                                      // shown as text, never parsed
  assert.match(root.title, /健康节点 30\/41/);
  r.win.__agyNetPill.update({ selected: null, level: 'bad', reason: 'no-eligible-exit', total: 41, healthy: 0 });
  assert.match(root.className, /bad/);
  assert.match(root.title, /没有可用出口/);
});

test('renderer never fights ag-context-meter or mutates light DOM on steady refreshes', () => {
  // Case A: context-viewer in titlebar WITHOUT Open IDE anchor -> pill docks right AFTER meter (zero ping-pong)
  const domA = fakeDom();
  const meterA = domA.mk('div'); meterA.id = 'ag-context-meter';
  const otherBtn = domA.mk('button'); otherBtn.textContent = 'Settings';
  domA.right.appendChild(meterA); domA.right.appendChild(otherBtn);
  const rA = runRenderer(domA);
  assert.deepEqual(domA.right.children.map((c) => c.id || c.textContent), ['ag-context-meter', 'agy-net-pill', 'Settings']);
  const insertsAfterMount = domA.right._insertCount;
  const hostA = domA.right.children[1];
  const attrsAfterMount = hostA._setAttrCount;
  rA.win.__agyNetPill.mount();
  rA.triggerMutation([{ target: domA.right }]);
  rA.win.__agyNetPill.update({ selected: 'HK', level: 'ok', latency_ms: 88, healthy: 10, total: 10 });
  rA.win.__agyNetPill.update({ selected: 'HK', level: 'ok', latency_ms: 132, healthy: 10, total: 10 });
  rA.win.__agyNetPill.update({ selected: 'HK', level: 'ok', latency_ms: null, healthy: 10, total: 10 });
  assert.equal(domA.right._insertCount, insertsAfterMount);                        // zero re-insertions during refreshes
  assert.equal(hostA._setAttrCount, attrsAfterMount);                              // zero redundant data-theme writes
  const subA = hostA._shadow.children.find((c) => c.className && c.className.indexOf('pill') >= 0).children.find((c) => c.className === 'lat');
  assert.equal(subA.style.display, '');                                            // latency slot width stays reserved
  assert.equal(subA.style.visibility, 'hidden');

  // Case B: context-viewer in titlebar WITH Open IDE button -> pill docks BEFORE meter and stays put
  const domB = fakeDom();
  const meterB = domB.mk('div'); meterB.id = 'ag-context-meter';
  const openIde = domB.mk('button'); openIde.textContent = 'Open IDE';
  domB.right.appendChild(meterB); domB.right.appendChild(openIde);
  const rB = runRenderer(domB);
  assert.deepEqual(domB.right.children.map((c) => c.id || c.textContent), ['agy-net-pill', 'ag-context-meter', 'Open IDE']);
  const insertsB = domB.right._insertCount;
  rB.win.__agyNetPill.mount();
  assert.equal(domB.right._insertCount, insertsB);

  // Case C: context-viewer mounted on document.body (or aux sidebar) -> pill ignores it and stays in titlebar
  const domC = fakeDom();
  const meterC = domC.mk('div'); meterC.id = 'ag-context-meter';
  domC.body.appendChild(meterC);
  runRenderer(domC);
  assert.equal(domC.right.children.filter((c) => c.id === 'agy-net-pill').length, 1);
  assert.equal(domC.body.children.filter((c) => c.id === 'agy-net-pill').length, 0);
});

test('renderer migrates from floating fallback into titlebar once React mounts it', () => {
  const dom = fakeDom();
  dom.bar.remove();                                                                // titlebar not rendered yet at dom-ready
  const r = runRenderer(dom);
  assert.equal(dom.body.children.filter((c) => c.id === 'agy-net-pill').length, 1);
  dom.body.appendChild(dom.bar);                                                   // React mounts titlebar later
  r.triggerMutation([{ target: dom.body }]);
  assert.equal(dom.right.children.filter((c) => c.id === 'agy-net-pill').length, 1);
  assert.equal(dom.body.children.filter((c) => c.id === 'agy-net-pill').length, 0);
});
