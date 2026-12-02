# Cross-Platform Troubleshooting & Rollback Guide

## 1. Where Does Antigravity Load Global Plugins From?

| Platform | Global Plugins Directory |
| :--- | :--- |
| **Linux** | `~/.gemini/config/plugins/` |
| **macOS** | `~/.gemini/config/plugins/` |
| **Windows** | `%USERPROFILE%\.gemini\config\plugins\` |

Antigravity automatically discovers every subdirectory inside `plugins/` that contains a valid `plugin.json`.

## 2. Newly Installed Skills or MCP Tools Do Not Appear

1. **Start a New Session**: Skills, rules, and `SessionStart` hooks are loaded when a new conversation initializes. Existing open conversations will not hot-reload newly added plugins.
2. **Check Plugin Status**: Open **Customizations → Installed** in Antigravity Desktop / IDE and verify the plugin toggle is **Enabled**.
3. **Validate JSON Syntax**: A single trailing comma in `plugin.json`, `mcp_config.json`, or `hooks.json` will cause Antigravity to skip the plugin silently. Validate with:
   ```bash
   python3 -m json.tool ~/.gemini/config/plugins/<plugin-name>/plugin.json
   ```
   Or if `agy` CLI is installed:
   ```bash
   agy plugin validate --strict ~/.gemini/config/plugins/<plugin-name>
   ```

## 3. Platform-Specific Notes

### Windows
- **Python command**: If `python3` resolves to the Microsoft Store stub, use `python` or `py -3` when running `literature-review` scripts (`build_review.py` / `self_check.py`).
- **PowerShell execution policy**: If running `agy-fast`'s `install.ps1` fails due to execution policy, use the universal `npx -y agy-fast install` command instead.
- **Path separators**: Always keep forward slashes `/` inside `plugin.json` and `SKILL.md` relative links.

### macOS
- **`antigravity-context-viewer` & App Signatures**: Modern Antigravity `.app` bundles enforce `ElectronAsarIntegrity`. Modifying `app.asar` can invalidate the signature and break `language_server` or scheduled tasks. Always run `node cli.js check` first and prefer patchless `node cli.js watch`.

### Linux
- **Node.js Version**: `agy-fast` requires Node.js >= 20; `antigravity-context-viewer` requires Node.js >= 22.4.0. Verify with `node -v`.
- **Headless / Remote Environments**: `literature-review` generates offline self-contained HTML using Python 3.10+ standard library only (no browser required for generation). Browser verification can be skipped or previewed via a local `127.0.0.1` HTTP server.

## 4. Network: Disconnects Behind a Proxy

Full diagnosis workflow: [`network-debugging-playbook.md`](network-debugging-playbook.md). Quick triage — look in `language_server.log` (Linux `~/.config/Antigravity/logs/`, macOS `~/Library/Application Support/Antigravity/logs/`, Windows `%APPDATA%\Antigravity\logs\`):

| You see | Likely cause | Next step |
| :--- | :--- | :--- |
| `Agent execution terminated due to error` + `stream reading error: unexpected EOF` | A proxy node/CDN cuts streaming connections | Install `agy-net-guardian` (after the read-only plan) |
| App closes ~10 s after start, log has `userinfo … EOF` | The current node blocks `www.googleapis.com` (auth) | Same module; its health gate tests auth **and** inference |
| Constant `Detected location: CN` 403 lines, app otherwise fine | Account/service-side check, identical through every exit | Ignore; not fixable by choosing nodes |
| `agy-guardian status` says `group 'Antigravity' not found` | Merge block not applied / subscription profile re-applied | Re-run `install.py --apply`, or click the profile once in Clash Verge |
| `install.py` exits `2` (`CONFLICT`) | Your merge file already defines `prepend-rules`/`prepend-proxy-groups`, or a group named `Antigravity` exists | Merge the printed block by hand, or `--group <other-name>` |
| `install.py` exits `3` | No mihomo controller reachable | Enable the external controller in your client; pass `--secret` if it has one |
| `deep-profile`: "needs PyYAML" | Optional dependency missing | `python3 -m pip install --user pyyaml` |
| `pinned=-` for a moment in `status` | mihomo clears a pin when its own health check marks that node dead | Normal; the guardian re-pins on the next cycle |

Service logs: `journalctl --user -u agy-guardian -n 30 --no-pager -o cat`. Stop temporarily: `systemctl --user stop agy-guardian` (control returns to the proxy client's own `fallback`).

## 5. Clean Uninstall & Full Rollback

Because `made-in-heaven` installs everything under isolated plugin namespaces without modifying your existing personal plugins, rollback is completely non-destructive:

- **Remove bundled skills**: delete `~/.gemini/config/plugins/made-in-heaven-skills/` (or disable `made-in-heaven-skills` in Antigravity UI).
- **Remove `agy-fast`**: run `npx -y agy-fast uninstall` or delete `~/.gemini/config/plugins/agy-fast/`.
- **Remove `visual-explainer`**: delete `~/.gemini/config/plugins/visual-explainer/`.
- **Revert `antigravity-context-viewer`**: run `node cli.js restore` (if ASAR-patched) or `node cli.js stop-watch` (if using `watch`), then delete its clone directory.
- **Remove `agy-net-guardian`**: `python3 modules/network/agy-net-guardian/install.py --uninstall --apply` (stops and removes the service, removes the managed block from your merge file and the hot-applied lines, deletes the binary; add `--purge` to also delete its local config/state). Timestamped backups (`*.mih-backup-*`) are left next to every edited file.
