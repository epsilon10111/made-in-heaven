# `agy-fast` — Latency, Quota & Tool-Call Accelerator

> **Upstream**: [INK-Q/agy-fast](https://github.com/INK-Q/agy-fast) · **License**: MIT · **Category**: Performance & Latency · **Invasiveness**: Zero client patching (native Antigravity plugin)

## What It Adds to Antigravity

- **5 Eager Local MCP Tools**: `batch_search`, `apply_edits`, `read_slices`, `quick_outline`, `run_checks` — consolidates high-frequency search, symbol outlining, atomic multi-file edits, and concurrent checks to reduce serial cloud safety reviews and LLM turns.
- **`SessionStart` Hook (`agy-fast-snapshot`)**: Injects a compact workspace snapshot (git branch, dirty files, key manifests) at session start in under 50 ms.
- **Tool Routing Rules (`rules/AGENTS.md`)**: Guides the agent on when to prefer native `read_file` vs batched MCP tools, plus image/context hygiene tips.

## Prerequisites

- **Node.js >= 20** (zero runtime npm dependencies required).
- Optional: [`ripgrep` (`rg`)](https://github.com/BurntSushi/ripgrep) for faster code search (falls back cleanly to pure Node.js if unavailable).

## Cross-Platform Installation

### Option A — Universal (`npx`, macOS / Linux / Windows)

```bash
npx -y agy-fast install
```

### Option B — Official Shell Installers

- **macOS / Linux**:
  ```bash
  curl -fsSL https://raw.githubusercontent.com/INK-Q/agy-fast/main/install.sh | sh
  ```
- **Windows (PowerShell)**:
  ```powershell
  irm https://raw.githubusercontent.com/INK-Q/agy-fast/main/install.ps1 | iex
  ```

### Option C — Git Clone Fallback

```bash
git clone --depth 1 https://github.com/INK-Q/agy-fast.git /tmp/agy-fast
node /tmp/agy-fast/scripts/install.mjs install
```

## Verification

1. Confirm `~/.gemini/config/plugins/agy-fast/plugin.json` exists (`%USERPROFILE%\.gemini\config\plugins\agy-fast\plugin.json` on Windows).
2. If `agy` CLI is available:
   ```bash
   agy plugin validate --strict ~/.gemini/config/plugins/agy-fast
   agy plugin enable agy-fast
   ```
3. In Antigravity Desktop / IDE: open **Customizations → Installed**, confirm `agy-fast` is enabled, and start a **new session**.

## Uninstall / Rollback

```bash
npx -y agy-fast uninstall
# Or remove ~/.gemini/config/plugins/agy-fast manually
```
