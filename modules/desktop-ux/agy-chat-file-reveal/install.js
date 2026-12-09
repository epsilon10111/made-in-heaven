#!/usr/bin/env node
'use strict';
/* agy-chat-file-reveal installer - adds a native "Reveal in File Manager" right-click menu to edited files and
 * `file://` links in the Antigravity chat window. Zero dependencies (Node >= 18). Default is a READ-ONLY PLAN;
 * nothing is written without --apply.
 *
 *   node install.js                 plan: what would change, nothing written
 *   node install.js --apply         back up app.asar (sha256 recorded), patch, verify the rebuilt archive, replace
 *   node install.js --status        is the patch present / does the live asar match the recorded one
 *   node install.js --uninstall     remove ONLY this module's files & marker block (preserves sibling patches)
 *   node install.js --restore       put the recorded original back (refuses if backup hash mismatches)
 *   node install.js --asar <path>   a non-default app.asar (used by the tests)
 *
 * It never starts, stops or signals Antigravity. Changes take effect the next time the user quits and reopens it.
 */
const fs = require('fs');
const os = require('os');
const path = require('path');
const crypto = require('crypto');

const MARK_BEGIN = '// --- agy-chat-file-reveal injection start ---';
const MARK_END = '// --- agy-chat-file-reveal injection end ---';
const HOOK_LINE = 'try { require("./agy-chat-file-reveal").install(win); } catch (e) { }';
const ANCHOR = 'void loadHubWindowUrl(win, url, { skipBootstrapMint });';
const MAIN_FILE = 'dist/agy-chat-file-reveal.js';
const RENDERER_FILE = 'dist/agy-chat-file-reveal-renderer.js';
const UTILS = 'dist/utils.js';
const SRC = path.join(__dirname, 'src');

const sha = (b) => crypto.createHash('sha256').update(b).digest('hex');
const defaultAsar = () => process.platform === 'darwin'
  ? '/Applications/Antigravity.app/Contents/Resources/app.asar'
  : process.platform === 'win32'
    ? path.join(process.env.LOCALAPPDATA || os.homedir(), 'Programs', 'Antigravity', 'resources', 'app.asar')
    : path.join(os.homedir(), '.local', 'opt', 'antigravity', 'resources', 'app.asar');
const stateDir = () => process.env.AGY_CHAT_FILE_REVEAL_HOME || (process.platform === 'win32'
  ? path.join(process.env.LOCALAPPDATA || os.homedir(), 'agy-chat-file-reveal')
  : path.join(process.env.XDG_STATE_HOME || path.join(os.homedir(), '.local', 'state'), 'agy-chat-file-reveal'));

// ---------------------------------------------------------------- asar (read + rebuild), zero dependencies
function readAsar(buf) {
  const hsz = buf.readUInt32LE(4), jlen = buf.readUInt32LE(12), base = 8 + hsz;
  const header = JSON.parse(buf.toString('utf8', 16, 16 + jlen));
  const files = [];
  (function walk(node, p) {
    for (const [k, e] of Object.entries(node.files)) { if (e.files) walk(e, p + k + '/'); else files.push({ p: p + k, e }); }
  })(header, '');
  return { header, base, files, buf };
}

function entryOf(header, rel) {
  let node = header;
  for (const seg of rel.split('/')) { if (!node.files || !node.files[seg]) return null; node = node.files[seg]; }
  return node;
}

function readFileFrom(a, rel) {
  const e = entryOf(a.header, rel);
  if (!e || e.unpacked) return null;
  const off = a.base + Number(e.offset);
  return a.buf.subarray(off, off + e.size);
}

function integrityOf(b) {
  const block = 4 * 1024 * 1024, blocks = [];
  for (let i = 0; i < b.length; i += block) blocks.push(sha(b.subarray(i, i + block)));
  if (!blocks.length) blocks.push(sha(Buffer.alloc(0)));
  return { algorithm: 'SHA256', hash: sha(b), blockSize: block, blocks };
}

/** Rebuild the archive with `changes` ({rel: Buffer | null}) applied. `null` deletes an entry. */
function rebuild(a, changes) {
  const header = JSON.parse(JSON.stringify(a.header));
  for (const [rel, data] of Object.entries(changes)) {
    const parts = rel.split('/');
    if (data === null) {
      let node = header;
      for (let i = 0; i < parts.length - 1; i++) {
        if (!node.files || !node.files[parts[i]]) { node = null; break; }
        node = node.files[parts[i]];
      }
      if (node && node.files) delete node.files[parts[parts.length - 1]];
      continue;
    }
    let node = header;
    for (let i = 0; i < parts.length - 1; i++) {
      node.files[parts[i]] = node.files[parts[i]] || { files: {} };
      node = node.files[parts[i]];
    }
    const name = parts[parts.length - 1];
    node.files[name] = { size: data.length, offset: '0', integrity: integrityOf(data) };
  }
  const list = [];
  (function walk(node, p) {
    for (const [k, e] of Object.entries(node.files)) { if (e.files) walk(e, p + k + '/'); else list.push({ p: p + k, e }); }
  })(header, '');
  const packed = list.filter((f) => !f.e.unpacked).sort((x, y) => {
    const ox = changes[x.p] ? Infinity : Number(x.e.offset), oy = changes[y.p] ? Infinity : Number(y.e.offset);
    return ox - oy || (x.p < y.p ? -1 : 1);
  });
  const parts = []; let off = 0;
  for (const f of packed) {
    const data = changes[f.p] || a.buf.subarray(a.base + Number(f.e.offset), a.base + Number(f.e.offset) + f.e.size);
    f.e.offset = String(off); off += data.length; parts.push(data);
  }
  const json = Buffer.from(JSON.stringify(header), 'utf8');
  const pad = (4 - (json.length % 4)) % 4, payload = 4 + json.length + pad;
  const head = Buffer.alloc(16);
  head.writeUInt32LE(4, 0); head.writeUInt32LE(payload + 4, 4); head.writeUInt32LE(payload, 8); head.writeUInt32LE(json.length, 12);
  return Buffer.concat([head, json, Buffer.alloc(pad), ...parts]);
}

// ---------------------------------------------------------------- patch logic
function patchUtils(src) {
  if (src.includes(MARK_BEGIN)) return { src, changed: false, reason: 'already patched' };
  const hits = src.split(ANCHOR).length - 1;
  if (hits !== 1) return { src, changed: false, reason: 'anchor found ' + hits + ' time(s), expected exactly 1', error: true };
  const idx = src.indexOf(ANCHOR);
  const lineStart = src.lastIndexOf('\n', idx) + 1;
  const indent = src.slice(lineStart, idx).match(/^\s*/)[0];
  const block = [indent + MARK_BEGIN, indent + HOOK_LINE, indent + MARK_END, ''].join('\n');
  return { src: src.slice(0, lineStart) + block + src.slice(lineStart), changed: true };
}

function unpatchUtils(src) {
  const re = new RegExp('[ \\t]*' + MARK_BEGIN.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '[\\s\\S]*?' +
    MARK_END.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '\\r?\\n?', 'g');
  return src.replace(re, '');
}

function integrityFuse(exePath) {
  try {
    const d = fs.readFileSync(exePath);
    const i = d.indexOf('dL7pKGdnNz796PbbjQWNKmHXBZaB9tsX');
    if (i < 0) return { known: false };
    const wire = d.subarray(i + 32, i + 32 + 12);
    const len = wire[1];
    const states = Array.from(wire.subarray(2, 2 + len));
    return { known: true, asarIntegrity: states[4] === 49, onlyLoadFromAsar: states[5] === 49 };
  } catch (e) { return { known: false }; }
}

function syntaxOk(source) {
  try { new (require('vm').Script)(source); return true; } catch (e) { return false; }
}

function exePathFor(asarPath) {
  const res = path.dirname(asarPath);
  if (path.basename(res) === 'Resources') return path.join(res, '..', 'MacOS', 'Antigravity');
  return path.join(res, '..', process.platform === 'win32' ? 'Antigravity.exe' : 'antigravity');
}

function detectSiblings(utilsSrc) {
  const out = [];
  if (utilsSrc.includes('Antigravity Context Meter')) out.push('antigravity-context-viewer');
  if (utilsSrc.includes('agy-net-pill injection start')) out.push('agy-net-pill');
  return out;
}

// ---------------------------------------------------------------- commands
function plan(asarPath) {
  const buf = fs.readFileSync(asarPath), a = readAsar(buf);
  const utils = readFileFrom(a, UTILS);
  if (!utils) return { ok: false, msg: UTILS + ' not found in the archive (a different Antigravity build?)' };
  const utilsStr = utils.toString('utf8');
  const p = patchUtils(utilsStr);
  return {
    ok: !p.error,
    patched: !p.changed && p.reason === 'already patched',
    siblings: detectSiblings(utilsStr),
    patch: p, buf, a, utils,
  };
}

function cmdPlan(asarPath) {
  const r = plan(asarPath);
  console.log('asar      : ' + asarPath);
  console.log('sha256    : ' + sha(r.buf || fs.readFileSync(asarPath)));
  if (!r.ok && r.msg) { console.log('PROBLEM   : ' + r.msg); return 2; }
  console.log('anchor    : ' + (r.patch.error ? 'PROBLEM - ' + r.patch.reason : (r.patched ? 'already patched' : 'found exactly once')));
  console.log('siblings  : ' + (r.siblings.length ? r.siblings.join(', ') + ' (preserved)' : 'none'));
  const fuse = integrityFuse(exePathFor(asarPath));
  console.log('integrity : ' + (fuse.known ? (fuse.asarIntegrity ? 'asar-integrity fuse ENABLED - installer will refuse' : 'asar-integrity fuse disabled (patching is possible)') : 'fuse state unknown (checked again at --apply)'));
  console.log('\nWould do:');
  console.log('  1. back up app.asar to ' + path.join(stateDir(), 'app.asar.original') + ' and record its sha256');
  console.log('  2. add ' + MAIN_FILE + ' and ' + RENDERER_FILE + ', insert ONE guarded line in ' + UTILS);
  console.log('  3. rebuild the archive in memory, read every file back, syntax-check touched JS');
  console.log('  4. replace app.asar atomically. Antigravity is NOT touched; restart it yourself.');
  console.log('\nNothing was changed. Re-run with --apply to execute.');
  return r.ok ? 0 : 2;
}

function verifyArchive(origAsar, newBuf, changes) {
  const chk = readAsar(newBuf);
  for (const [rel, data] of Object.entries(changes)) {
    const got = readFileFrom(chk, rel);
    if (data === null) {
      if (got !== null) return 'verification failed: ' + rel + ' still present';
    } else if (!got || Buffer.compare(got, data) !== 0) {
      return 'verification failed for ' + rel;
    }
  }
  for (const f of origAsar.files.filter((x) => !x.e.unpacked && !Object.prototype.hasOwnProperty.call(changes, x.p))) {
    const x = readFileFrom(origAsar, f.p), y = readFileFrom(chk, f.p);
    if (!y || Buffer.compare(x, y) !== 0) return 'verification failed: ' + f.p + ' changed';
  }
  return null;
}

function cmdApply(asarPath, opts) {
  const r = plan(asarPath);
  if (!r.ok) { console.error('refusing: ' + (r.msg || r.patch.reason)); return 2; }
  const exe = (opts && opts.exe) || exePathFor(asarPath);
  const fuse = integrityFuse(exe);
  if (fuse.known && fuse.asarIntegrity) { console.error('refusing: the app validates app.asar integrity (fuse enabled)'); return 2; }
  const mainSrc = fs.readFileSync(path.join(SRC, 'agy-chat-file-reveal.js'));
  const rendSrc = fs.readFileSync(path.join(SRC, 'reveal-renderer.js'));
  if (!syntaxOk(mainSrc.toString('utf8')) || !syntaxOk(rendSrc.toString('utf8')) || !syntaxOk(r.patch.src)) {
    console.error('refusing: a file to be written does not parse'); return 2;
  }
  const curMain = readFileFrom(r.a, MAIN_FILE), curRend = readFileFrom(r.a, RENDERER_FILE);
  if (r.patched && curMain && curRend && Buffer.compare(curMain, mainSrc) === 0 && Buffer.compare(curRend, rendSrc) === 0) {
    console.log('already patched; nothing to do'); return 0;
  }
  const dir = stateDir(); fs.mkdirSync(dir, { recursive: true, mode: 0o700 });
  const bak = path.join(dir, 'app.asar.original');
  const manifestPath = path.join(dir, 'manifest.json');
  let prevRec = null; try { prevRec = JSON.parse(fs.readFileSync(manifestPath, 'utf8')); } catch (e) { /* none */ }
  let origSha = sha(r.buf);
  if (fs.existsSync(bak) && prevRec && prevRec.originalSha256 && sha(fs.readFileSync(bak)) === prevRec.originalSha256) {
    origSha = prevRec.originalSha256;
  } else if (!fs.existsSync(bak)) {
    fs.copyFileSync(asarPath, bak); fs.chmodSync(bak, 0o600);
  } else if (sha(fs.readFileSync(bak)) !== origSha) {
    console.error('refusing: a backup exists that does not match this archive; remove ' + bak + ' first'); return 2;
  }
  const changes = { [MAIN_FILE]: mainSrc, [RENDERER_FILE]: rendSrc, [UTILS]: Buffer.from(r.patch.src, 'utf8') };
  const out = rebuild(r.a, changes);
  const err = verifyArchive(r.a, out, changes);
  if (err) { console.error(err); return 3; }
  const tmp = asarPath + '.agy-chat-file-reveal.tmp';
  fs.writeFileSync(tmp, out); fs.chmodSync(tmp, fs.statSync(asarPath).mode & 0o777);
  fs.renameSync(tmp, asarPath);
  fs.writeFileSync(manifestPath, JSON.stringify({
    asar: asarPath, originalSha256: origSha, patchedSha256: sha(out), at: new Date().toISOString(), backup: bak,
  }, null, 2), { mode: 0o600 });
  console.log((r.patched ? 'updated patch.' : 'patched.') + ' original sha256 ' + origSha);
  console.log('backup   : ' + bak);
  console.log('Quit ALL Antigravity windows (including the tray icon) and reopen it for right-click file reveal to take effect.');
  return 0;
}

function cmdUninstall(asarPath) {
  const buf = fs.readFileSync(asarPath), a = readAsar(buf);
  const utils = readFileFrom(a, UTILS);
  if (!utils) { console.error('refusing: ' + UTILS + ' not found'); return 2; }
  const src = utils.toString('utf8');
  const hasMark = src.includes(MARK_BEGIN);
  const hasFiles = !!(readFileFrom(a, MAIN_FILE) || readFileFrom(a, RENDERER_FILE));
  if (!hasMark && !hasFiles) { console.log('not patched by agy-chat-file-reveal; nothing to uninstall'); return 0; }
  const cleaned = unpatchUtils(src);
  if (!syntaxOk(cleaned)) { console.error('refusing: unpatched utils.js does not parse'); return 2; }
  const changes = { [UTILS]: Buffer.from(cleaned, 'utf8'), [MAIN_FILE]: null, [RENDERER_FILE]: null };
  const out = rebuild(a, changes);
  const err = verifyArchive(a, out, changes);
  if (err) { console.error(err); return 3; }
  const tmp = asarPath + '.agy-chat-file-reveal.tmp';
  fs.writeFileSync(tmp, out); fs.chmodSync(tmp, fs.statSync(asarPath).mode & 0o777);
  fs.renameSync(tmp, asarPath);
  console.log('uninstalled agy-chat-file-reveal (sibling patches preserved). Restart Antigravity to apply.');
  return 0;
}

function cmdStatus(asarPath) {
  const buf = fs.readFileSync(asarPath), a = readAsar(buf);
  const utils = readFileFrom(a, UTILS);
  const utilsStr = utils ? utils.toString('utf8') : '';
  const has = utilsStr.includes(MARK_BEGIN);
  const m = path.join(stateDir(), 'manifest.json');
  let rec = null; try { rec = JSON.parse(fs.readFileSync(m, 'utf8')); } catch (e) { /* none */ }
  console.log(JSON.stringify({
    asar: asarPath, sha256: sha(buf), patched: has,
    files: !!(readFileFrom(a, MAIN_FILE) && readFileFrom(a, RENDERER_FILE)),
    siblings: detectSiblings(utilsStr),
    recorded: rec ? { originalSha256: rec.originalSha256, patchedSha256: rec.patchedSha256, matchesNow: rec.patchedSha256 === sha(buf) } : null,
  }, null, 2));
  return 0;
}

function cmdRestore(asarPath) {
  const dir = stateDir(), bak = path.join(dir, 'app.asar.original');
  let rec = null; try { rec = JSON.parse(fs.readFileSync(path.join(dir, 'manifest.json'), 'utf8')); } catch (e) { /* none */ }
  if (!fs.existsSync(bak) || !rec) { console.error('no recorded backup; nothing to restore'); return 2; }
  if (sha(fs.readFileSync(bak)) !== rec.originalSha256) { console.error('backup does not match its recorded sha256; refusing'); return 2; }
  const cur = readAsar(fs.readFileSync(asarPath));
  const u = readFileFrom(cur, UTILS);
  if (u && !u.toString('utf8').includes(MARK_BEGIN)) {
    console.log('the live archive is not patched by this tool (an update replaced it?); leaving it alone'); return 0;
  }
  const tmp = asarPath + '.agy-chat-file-reveal.tmp';
  fs.copyFileSync(bak, tmp); fs.renameSync(tmp, asarPath);
  console.log('restored original app.asar (' + rec.originalSha256 + '). Restart Antigravity to apply.');
  return 0;
}

function main(argv) {
  const args = argv.slice(2);
  const i = args.indexOf('--asar');
  const asarPath = i >= 0 ? path.resolve(args[i + 1]) : defaultAsar();
  if (!fs.existsSync(asarPath)) { console.error('app.asar not found: ' + asarPath + ' (use --asar <path>)'); return 2; }
  if (args.includes('--status')) return cmdStatus(asarPath);
  if (args.includes('--uninstall')) return cmdUninstall(asarPath);
  if (args.includes('--restore')) return cmdRestore(asarPath);
  if (args.includes('--apply')) return cmdApply(asarPath, {});
  return cmdPlan(asarPath);
}

if (require.main === module) process.exit(main(process.argv));
module.exports = { readAsar, rebuild, readFileFrom, patchUtils, unpatchUtils, integrityOf, integrityFuse, cmdApply, cmdUninstall, cmdRestore, cmdStatus, plan, MARK_BEGIN, MARK_END, ANCHOR, UTILS, MAIN_FILE, RENDERER_FILE };
