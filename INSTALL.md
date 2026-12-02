# Manual & Agent Installation Guide

> **Fastest path**: You do not need to run commands by hand — copy the one-click prompt from [`README.md`](README.md#01--one-prompt-agent-setup) and send it to your Antigravity Agent. It will follow [`AGENTS.md`](AGENTS.md) and [`manifest.json`](manifest.json) automatically.

If you prefer manual control or offline review, follow the per-module instructions below.

---

## Target Directory by OS

| Platform | Antigravity Global Plugins Root (`<PLUGINS_DIR>`) |
| :--- | :--- |
| **Linux** | `~/.gemini/config/plugins` |
| **macOS** | `~/.gemini/config/plugins` |
| **Windows** | `%USERPROFILE%\.gemini\config\plugins` |

---

## 1. Install Bundled Skills (`literature-review` & `apple-design`)

Clone this repository, then package the bundled skills under an isolated plugin namespace (`made-in-heaven-skills`) so you can toggle them cleanly inside Antigravity **Customizations → Installed**.

### Linux / macOS

```bash
git clone https://github.com/epsilon10111/made-in-heaven.git
cd made-in-heaven

mkdir -p ~/.gemini/config/plugins/made-in-heaven-skills/skills
cat <<'EOF' > ~/.gemini/config/plugins/made-in-heaven-skills/plugin.json
{
  "name": "made-in-heaven-skills",
  "displayName": "Made in Heaven Skills",
  "version": "1.0.0",
  "description": "Curated Antigravity skills installed from made-in-heaven."
}
EOF

# Copy whichever skills you want:
cp -R modules/skills/literature-review ~/.gemini/config/plugins/made-in-heaven-skills/skills/
cp -R modules/skills/apple-design ~/.gemini/config/plugins/made-in-heaven-skills/skills/

# Verify literature-review (Python 3.10+)
python3 ~/.gemini/config/plugins/made-in-heaven-skills/skills/literature-review/scripts/self_check.py
```

### Windows (PowerShell)

```powershell
git clone https://github.com/epsilon10111/made-in-heaven.git
cd made-in-heaven

$pluginRoot = Join-Path $env:USERPROFILE ".gemini\config\plugins\made-in-heaven-skills"
New-Item -ItemType Directory -Force -Path (Join-Path $pluginRoot "skills") | Out-Null

@'
{
  "name": "made-in-heaven-skills",
  "displayName": "Made in Heaven Skills",
  "version": "1.0.0",
  "description": "Curated Antigravity skills installed from made-in-heaven."
}
'@ | Set-Content -Encoding UTF8 (Join-Path $pluginRoot "plugin.json")

# Copy whichever skills you want:
Copy-Item -Recurse -Force "modules\skills\literature-review" (Join-Path $pluginRoot "skills\literature-review")
Copy-Item -Recurse -Force "modules\skills\apple-design" (Join-Path $pluginRoot "skills\apple-design")

# Verify literature-review (Python 3.10+)
python (Join-Path $pluginRoot "skills\literature-review\scripts\self_check.py")
```

---

## 2. Install Upstream Modules (Declarative)

Each upstream module has a dedicated cross-platform guide with prerequisites, verification, and rollback steps:

| Module | Guide | Quick Command |
| :--- | :--- | :--- |
| **`agy-fast`** | [`modules/upstream/agy-fast.md`](modules/upstream/agy-fast.md) | `npx -y agy-fast install` |
| **`visual-explainer`** | [`modules/upstream/visual-explainer.md`](modules/upstream/visual-explainer.md) | `agy plugin install https://github.com/nicobailon/visual-explainer` |
| **`antigravity-context-viewer`** | [`modules/upstream/antigravity-context-viewer.md`](modules/upstream/antigravity-context-viewer.md) | `node cli.js check` → `node cli.js install` (Linux/Win) or `node cli.js watch` (macOS) |

---

## 3. Network Stability (Optional — only if Antigravity disconnects behind a proxy)

`agy-net-guardian` fixes `Agent execution terminated due to error` caused by proxy nodes that cut streaming connections. It edits your proxy client's merge config and installs a user service, so it is **opt-in and always starts with a read-only plan**. Requirements: Python ≥ 3.8 and a mihomo-based client with its external controller enabled (Clash Verge Rev is fully automated; PyYAML is needed only for `deep-profile`). Full guide: [`modules/network/agy-net-guardian/GUIDE.md`](modules/network/agy-net-guardian/GUIDE.md). If you are an agent or want the reasoning first: [`docs/network-debugging-playbook.md`](docs/network-debugging-playbook.md).

```bash
git clone https://github.com/epsilon10111/made-in-heaven.git && cd made-in-heaven

python3 modules/network/agy-net-guardian/install.py           # 1. read-only plan (changes nothing)
python3 modules/network/agy-net-guardian/install.py --apply   # 2. after you have read the plan
agy-guardian deep-profile                                      # 3. ~3 min: which nodes cut idle streams (isolated, safe)
agy-guardian status                                            # 4. nodes, current pick, strikes, idle survival
```

Notes:
- **Your subscription is never read into the repo**: the installer discovers nodes from your running client; nothing node-specific is stored here. Changing provider later needs no edits — re-run `agy-guardian deep-profile`.
- Every file it edits is backed up (`*.mih-backup-<timestamp>`) and validated with `mihomo -t` before the live reload; a failed reload restores the original.
- **Platforms**: Linux + Clash Verge Rev tested. macOS paths are implemented but untested; on Windows run `python agy-guardian run` from Task Scheduler with `--controller http://127.0.0.1:<port>` (no service installer).
- Remove everything: `python3 modules/network/agy-net-guardian/install.py --uninstall --apply` (`--purge` also deletes the guardian's local config/state).
- Contributors: run the offline tests (`python3 -m unittest discover -s modules/network/agy-net-guardian/tests -v`) and the secret scanner (`python3 tools/check-no-secrets.py`) before every commit. To enforce the scanner automatically: `git config core.hooksPath .githooks`.

---

## 4. Recommended Desktop & CLI Settings

See [`docs/app-settings-guide.md`](docs/app-settings-guide.md) for recommended Sandbox, execution policy, context compaction, and notification preferences.

## 5. Troubleshooting & Uninstall

See [`docs/troubleshooting.md`](docs/troubleshooting.md) for platform caveats and clean one-step rollback commands.
