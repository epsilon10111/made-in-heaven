# `agy-net-pill` — Proxy Connection Capsule in the Antigravity Title Bar

> **Source**: Bundled (this repository, MIT) · **Category**: Desktop UX · **Invasiveness**: Rewrites Antigravity Desktop's `app.asar` (backed up, one-command restore; explicit consent required) · **Platforms**: Linux tested · macOS / Windows paths implemented, untested · **Needs**: Node ≥ 18, and [`agy-net-guardian`](../../network/agy-net-guardian/GUIDE.md) running

## What You Get

A small capsule next to the context meter in the title bar of the main window:

| Capsule | Meaning |
| :--- | :--- |
| 🟢 `<exit name>  81 ms` | The guardian is running and Antigravity's exit is healthy. Hover for: health count, shunned exits, whether this exit proved it can generate. |
| 🟡 `<exit name>` | The exit was just refused or is still being probed; a switch is under way. |
| 🔴 `无出口` / `<exit name>` | Nothing eligible (new connections are refused), the local network is down, or the optional `region_pause` is on. Hover says which. |
| ⚪ `代理守护未运行` | No fresh status for 20 s — `agy-guardian` is not running. |

Its look follows the existing context-viewer capsule (11 px, rounded, the same green / amber / red pill colours, theme-aware).

## How It Works

1. `agy-guardian` (≥ 1.3.0) writes `~/.local/state/agy-net-guardian/status.json` every cycle. It holds node names and numbers only — never a server address, credential, URL or path.
2. A small main-process module reads that file every 3 s, **keeps a whitelist of nine fields** and pushes them into the page with `webContents.executeJavaScript`. No IPC channel, no preload change, no HTTP port, no network access.
3. The page script draws one Shadow-DOM node with `textContent` only (never `innerHTML`), re-attaches itself if the framework re-renders the title bar, and swallows every error.
4. The installer adds two files under `dist/` and **one guarded line** to `dist/utils.js`, right before the unique anchor `void loadHubWindowUrl(win, url, { skipBootstrapMint });`:
   `try { require("./agy-net-pill").install(win); } catch (e) { }`

## Install (agent: show the plan, get consent, never kill the running app)

```bash
node modules/desktop-ux/agy-net-pill/install.js            # read-only plan: sha256, anchor check, fuse check
node modules/desktop-ux/agy-net-pill/install.js --apply    # backup → rebuild in memory → read back → atomic replace
node modules/desktop-ux/agy-net-pill/install.js --status
```

`--apply` copies the original to `~/.local/state/agy-net-pill/app.asar.original` and records its sha256, rebuilds the archive in memory, reads **every file back** (all untouched files must be byte-identical, every integrity hash must be true, the touched files must parse), and only then replaces `app.asar` with an atomic rename. It refuses if the anchor is missing or ambiguous, or if Electron's asar-integrity fuse is enabled. It never starts, stops or signals Antigravity: **quit all Antigravity windows (tray icon too) and reopen it** to see the capsule.

## Restore

```bash
node modules/desktop-ux/agy-net-pill/install.js --restore
```

Puts the recorded original back (refuses if the backup does not match its recorded hash; leaves the archive alone if an app update already replaced our patch). A restart applies it.

## Works Alongside `antigravity-context-viewer`

Both hook the same window-creation function with their own start/end markers, so each removes only its own lines. If the context viewer is reinstalled or restored it rewrites its own block; re-run `--status` here afterwards and `--apply` again if the capsule disappeared.

## Limits (be honest with the user)

- **App updates replace `app.asar`.** The capsule then disappears (safe failure: the app is back to stock). Run `--apply` again.
- It needs a running `agy-guardian` ≥ 1.3.0; without it the capsule shows the grey "not running" state.
- The title-bar anchor was read from the app's bundle, not exercised in every window layout. If a page has no title bar the capsule floats at the top right instead.
- Hot injection (no restart) needs the app to be started with `--remote-debugging-port`, which this setup does not use.

## Tests (offline, no real app touched)

```bash
node --test modules/desktop-ux/agy-net-pill/tests/pill.test.js
```

14 tests build a synthetic `app.asar` in a temp directory: patch / idempotence / restore byte-for-byte, refusal on a missing anchor or an enabled integrity fuse, unpacked entries preserved, the whitelist, a corrupt or huge status file, a page that is not the local hub, and the renderer (text-only, idempotent, survives garbage input).
