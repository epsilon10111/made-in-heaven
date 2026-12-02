# `antigravity-context-viewer` — Desktop Context Meter, Quota Ring & Localization

> **Upstream**: [elviscjn-cjn/antigravity-context-viewer](https://github.com/elviscjn-cjn/antigravity-context-viewer) · **License**: MIT · **Category**: Desktop Client UX Enhancement · **Invasiveness**: **Desktop UI injection (ASAR patch or patchless CDP `watch`)**

> [!WARNING]
> Unlike standard Antigravity plugins, `antigravity-context-viewer` enhances the **Antigravity Desktop (Electron)** UI itself.
> - **Never** kill or force-restart the host Antigravity app from inside an active Antigravity conversation.
> - **macOS users**: Signed `.app` bundles with `ElectronAsarIntegrity` should prefer patchless **`node cli.js watch`** mode rather than modifying `app.asar` on disk.
> - Always run `node cli.js check` before installing, and note that `node cli.js restore` restores the original `app.asar` cleanly at any time.

## What It Adds to Antigravity Desktop

- **Live Context Window Meter**: Current session token usage, remaining budget, and per-model context settings.
- **Model Quota Ring**: Top-bar quota status, shared quota pools, 5-hour / weekly reset visibility, and low-quota alerts.
- **Generation Speed & Session Breakdown**: Tokens/sec, TTFT, turn duration, prompt/reply/thinking/tool stats, and historical usage heatmap.
- **Optional Enhancements**: Simplified Chinese / Traditional Chinese / English panel UI, optional Desktop Chinese localization (based on `Antigravity-Chinese-Localization`), and local proxy helpers.

## Prerequisites

- **Node.js >= 22.4.0** (zero external npm dependencies; ships a pure-Node ASAR engine).
- **Antigravity Desktop** installed on Linux, Windows, or macOS.

## Cross-Platform Installation

1. Clone the repository to a persistent local tool directory (e.g., `~/.local/share/antigravity-context-viewer` on Linux/macOS or `%USERPROFILE%\.antigravity-tools\antigravity-context-viewer` on Windows):
   ```bash
   git clone --depth 1 https://github.com/elviscjn-cjn/antigravity-context-viewer.git ~/.local/share/antigravity-context-viewer
   cd ~/.local/share/antigravity-context-viewer
   ```
2. Run preflight environment check:
   ```bash
   node cli.js check
   ```
3. Choose the appropriate mode for your platform:
   - **Linux / Windows (persistent ASAR patch)**:
     ```bash
     node cli.js install
     ```
     Then **manually quit all Antigravity Desktop windows** (including system tray) and reopen Antigravity.
   - **macOS (recommended patchless background watcher — preserves app signature)**:
     ```bash
     node cli.js watch
     ```
   - **Temporary live preview (renderer-only hot inject)**:
     ```bash
     node cli.js live
     ```

## Verification

After manually restarting Antigravity Desktop (or starting `watch`), verify installation status:

```bash
node cli.js status
```

## Uninstall / Clean Rollback

- **Restore patched `app.asar` (Linux / Windows)**:
  ```bash
  node cli.js restore
  ```
- **Stop patchless watcher (macOS / any OS)**:
  ```bash
  node cli.js stop-watch
  ```
