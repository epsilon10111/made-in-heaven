# `agy-chat-file-reveal` — Right-Click "Reveal in File Manager" for Chat Edited Files

> **Source**: Bundled (this repository, MIT) · **Category**: Desktop UX · **Invasiveness**: Rewrites Antigravity Desktop's `app.asar` (backed up, one-command uninstall/restore; explicit consent required) · **Platforms**: Linux tested · macOS / Windows paths implemented · **Needs**: Node ≥ 18

## What You Get

Right-click any edited file item, diff file header, or `file://` link inside the Antigravity chat window to open a native system context menu:

- **在文件管理器中打开 / Reveal in File Manager** — calls Electron's built-in `shell.showItemInFolder(...)` via Antigravity's existing `window.electronNative.revealInFilePicker` bridge.
- **复制绝对路径 / Copy Full Path** — copies the resolved absolute path.
- **复制相对路径 / Copy Relative Path** — shown when a workspace root is detected.
- **复制选中内容 / Copy** — preserved if text is currently selected.

If an element already has its own right-click menu, normal right-click leaves it untouched; hold **`Alt + Right-Click`** to force the file menu on any file card.

## How It Works

1. Zero new IPC channels, zero `preload.js` edits, zero polling timers, zero network requests.
2. A minimal main-process hook (`dist/agy-chat-file-reveal.js`) injects the event-driven renderer script (`dist/agy-chat-file-reveal-renderer.js`) into local `127.0.0.1` Hub windows only.
3. On right-click, the renderer resolves the local file path from (in priority order):
   - explicit `file://` anchors (`a[href^="file://"]`),
   - path attributes (`data-uri`, `data-file-path`, `data-path`, `title`, `aria-label`),
   - nearby React props / Fiber objects (ignoring workspace-root keys so ordinary chat prose never false-triggers),
   - relative path text inside interactive file chips combined with the active workspace root.
4. The installer adds two files under `dist/` and **one guarded line** to `dist/utils.js` right before `void loadHubWindowUrl(win, url, { skipBootstrapMint });`:
   `try { require("./agy-chat-file-reveal").install(win); } catch (e) { }`

## Install (agent: show the plan, get consent, never kill the running app)

```bash
node modules/desktop-ux/agy-chat-file-reveal/install.js            # read-only plan
node modules/desktop-ux/agy-chat-file-reveal/install.js --apply    # backup → rebuild → verify → atomic replace
node modules/desktop-ux/agy-chat-file-reveal/install.js --status
```

Then **quit all Antigravity windows (including the tray icon) and reopen it**.

## Uninstall / Restore

```bash
# Preferred when coexisting with agy-net-pill / antigravity-context-viewer:
node modules/desktop-ux/agy-chat-file-reveal/install.js --uninstall

# Or restore the exact pre-install backup of app.asar:
node modules/desktop-ux/agy-chat-file-reveal/install.js --restore
```

## Works Alongside `agy-net-pill` and `antigravity-context-viewer`

Each module uses its own start/end markers in `dist/utils.js`. `--uninstall` removes only `agy-chat-file-reveal`'s files and marker block without disturbing sibling patches.

## Limits

- **App updates replace `app.asar`.** Re-run `--apply` after updating Antigravity.
- **Local windows only.** In SSH Remote windows, Antigravity itself turns `revealInFilePicker` into a no-op because remote files cannot be opened in the local file manager.

## Tests (offline, no real app touched)

```bash
node --test modules/desktop-ux/agy-chat-file-reveal/tests/reveal.test.js
```
