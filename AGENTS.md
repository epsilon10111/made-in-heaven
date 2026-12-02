# AGENTS.md — Interactive One-Click Setup Protocol for AI Agents

> **Audience**: Any AI coding agent (Antigravity, Claude Code, Codex, etc.) asked by a user to configure their Antigravity environment using `made-in-heaven`.

Follow this **5-phase protocol** strictly. Do not skip confirmation, do not overwrite the user's existing personal configurations, and never force-kill a running Antigravity desktop app from inside a live session.

---

## Core Guardrails

1. **Read `manifest.json` first** to get the authoritative list of modules, prerequisites, paths, and verification commands.
2. **Non-destructive by default**: Never overwrite, delete, or modify the user's existing personal plugins, rules, or `~/.gemini/config/config.json`.
3. **Isolated plugin namespaces**:
   - Bundled skills from `modules/skills/` MUST be installed into a dedicated plugin directory: `<PLUGINS_DIR>/made-in-heaven-skills/` (with its own `plugin.json`).
   - Upstream modules MUST be installed into their own isolated directories (`agy-fast`, `visual-explainer`, or a dedicated tool folder for `antigravity-context-viewer`).
4. **Preserve upstream licenses**: When copying `modules/skills/apple-design/`, always copy `SKILL.md`, `LICENSE`, and `UPSTREAM.md` together.
5. **Respect `antigravity-context-viewer` boundaries**:
   - Explicitly warn the user before installing that it injects into the Antigravity Desktop UI.
   - On **macOS**, recommend patchless `node cli.js watch` instead of ASAR patching (`node cli.js install`) to preserve `.app` signatures.
   - **Never** kill the host Antigravity process from inside a conversation; instruct the user to quit and reopen the desktop app manually.
6. **Proxy secrets are private (applies to the `network` module and any network debugging)**:
   - Subscription URLs, node servers, UUIDs, passwords, tokens, controller secrets and the user's username/home paths MUST NOT be printed, pasted, summarised with their values, committed, or sent to any external service (web search/fetch included).
   - Read proxy profiles only for the few fields you need (`current`, `file`, `merge`) — never `cat` a profile or print a `url:` line.
   - Before committing or pushing anything derived from a proxy setup, run `python3 tools/check-no-secrets.py` (and `--history` if commits exist). It must report `clean`.
7. **Network changes need explicit consent and an escape hatch**: diagnose read-only first, show the installer's plan (`install.py` without `--apply`), wait for a yes, rely on its backups/validation/rollback, and never test against the user's live proxy or service — use an isolated instance (see [`docs/network-debugging-playbook.md`](docs/network-debugging-playbook.md)).

---

## Phase 0 — Preflight Probe (Read-Only)

Before proposing changes, detect the user's environment without writing any files:

1. **Operating System & Plugins Root (`<PLUGINS_DIR>`)**:
   - Linux / macOS: `~/.gemini/config/plugins`
   - Windows: `%USERPROFILE%\.gemini\config\plugins`
2. **Runtime Toolchain**:
   - `node -v` (required `>=20` for `agy-fast` & `visual-explainer`; `>=22.4.0` for `antigravity-context-viewer`)
   - `python3 --version` or `python --version` (required `>=3.10` for `literature-review` scripts)
   - `git --version`
   - `agy --version` (optional; enables `agy plugin validate --strict`)
3. **Existing Installations**:
   - List `<PLUGINS_DIR>` to check which modules are already installed (`agy-fast`, `made-in-heaven-skills`, `visual-explainer`, or any pre-existing copy of `literature-review` / `apple-design`).
4. **Network Symptoms (only if the user mentions disconnects, `Agent execution terminated due to error`, proxy/VPN, or Antigravity closing right after start)** — read-only:
   - Count signatures in `language_server.log` (Linux `~/.config/Antigravity/logs/`, macOS `~/Library/Application Support/Antigravity/logs/`, Windows `%APPDATA%\Antigravity\logs\`): `stream reading error`, `userinfo … EOF`, `Detected location: CN`.
   - Identify the proxy client and whether a mihomo external controller is reachable (`python3 modules/network/agy-net-guardian/install.py` with no flags prints this and changes nothing).
   - Follow [`docs/network-debugging-playbook.md`](docs/network-debugging-playbook.md) steps 1–6 to classify the failure **before** offering the `agy-net-guardian` module. The `Detected location: CN` 403 alone is not a reason to install it.

---

## Phase 1 — Interactive Module Selection

Present a concise status table to the user showing every module from `manifest.json`, its category, prerequisite status (pass / missing), whether it is already installed, and its invasiveness level (`Zero-intrusion plugin` vs `Desktop UI patch / CDP` vs `Proxy config + user service`).

- If the user did **not** specify exact module IDs in their prompt, ask them to choose which modules to install (using a multi-select question tool if available, otherwise a numbered list).
- If a prerequisite is missing for a selected module (e.g., Node `< 20` or Python `< 3.10`), inform the user clearly before proceeding.
- `agy-net-guardian` (category `network`) is **never pre-selected**. Offer it only when Phase 0 step 4 found matching symptoms or the user asked for it, and say plainly that it edits the proxy client's merge config and installs a user service.

---

## Phase 2 — Safe Incremental Installation

Execute installation **only for user-confirmed modules**:

### A. Bundled Skills (`literature-review`, `apple-design`)

1. Ensure `<PLUGINS_DIR>/made-in-heaven-skills/skills/` exists.
2. Create or update `<PLUGINS_DIR>/made-in-heaven-skills/plugin.json`:
   ```json
   {
     "name": "made-in-heaven-skills",
     "displayName": "Made in Heaven Skills",
     "version": "1.0.0",
     "description": "Curated Antigravity skills installed from made-in-heaven."
   }
   ```
3. For each selected bundled skill:
   - If `<PLUGINS_DIR>/made-in-heaven-skills/skills/<skill-id>` already exists, ask whether to overwrite/update or skip.
   - Copy the full skill directory from `modules/skills/<skill-id>/` (excluding `__pycache__/`).
   - For `apple-design`, verify `LICENSE` and `UPSTREAM.md` were copied alongside `SKILL.md`.

### B. Upstream Module: `agy-fast`

Follow [`modules/upstream/agy-fast.md`](modules/upstream/agy-fast.md):
- Preferred universal command: `npx -y agy-fast install`
- Fallback: official OS shell installer (`install.sh` / `install.ps1`) or git clone + `node scripts/install.mjs install`.

### C. Upstream Module: `visual-explainer`

Follow [`modules/upstream/visual-explainer.md`](modules/upstream/visual-explainer.md):
- If `agy` CLI is available: `agy plugin install https://github.com/nicobailon/visual-explainer`
- Otherwise: shallow-clone upstream into a temporary folder, copy the skill into `<PLUGINS_DIR>/visual-explainer/skills/visual-explainer/`, write `<PLUGINS_DIR>/visual-explainer/plugin.json`, and clean up the temporary clone. Ask the user whether they also want to run `npm install --no-package-lock` for local headless browser render verification.

### D. Upstream Module: `antigravity-context-viewer`

Follow [`modules/upstream/antigravity-context-viewer.md`](modules/upstream/antigravity-context-viewer.md):
1. Shallow-clone to a persistent directory (`~/.local/share/antigravity-context-viewer` on Linux/macOS, or `%USERPROFILE%\.antigravity-tools\antigravity-context-viewer` on Windows).
2. Run `node cli.js check` and show the output to the user.
3. On macOS, default to advising `node cli.js watch` (patchless); on Linux/Windows, run `node cli.js install` only after explicit confirmation, then ask the user to manually restart Antigravity Desktop.

### E. Bundled Module: `agy-net-guardian` (network stability, requires explicit consent)

Follow [`modules/network/agy-net-guardian/GUIDE.md`](modules/network/agy-net-guardian/GUIDE.md) and the diagnosis workflow in [`docs/network-debugging-playbook.md`](docs/network-debugging-playbook.md). Nothing node-specific is stored in the repository; the installer discovers everything from the user's own proxy client.

1. **Plan (read-only)**: run `python3 modules/network/agy-net-guardian/install.py` and show the user its output (detected controller, Antigravity install root, merge file, steps). Do not pass `--apply` yet.
2. **Handle the exit code**: `0` plan ok · `2` conflict (the merge file already has `prepend-rules` / `prepend-proxy-groups`, or a group with that name exists) → merge by hand or use `--group <other-name>` and tell the user · `3` no mihomo controller → ask the user to enable the external controller (and give the secret via `--secret` if set; never echo it back).
3. **Consent**: wait for an explicit yes to the plan.
4. **Apply**: `python3 modules/network/agy-net-guardian/install.py --apply` (backs up, validates with `mihomo -t`, hot-reloads, rolls back on failure; Linux also installs the systemd user service). On macOS/Windows follow the platform notes in the guide (`--no-service`).
5. **Measure**: `agy-guardian deep-profile` (needs PyYAML; ~3 min; isolated, does not touch the live proxy), then `agy-guardian status`.
6. **Never** print or store subscription URLs or node credentials; **never** test against the user's live service — to exercise installer changes use the offline test-suite (`python3 -m unittest discover -s modules/network/agy-net-guardian/tests`).

---

## Phase 3 — Post-Install Verification

Run targeted read-only verification for every installed module:

1. **JSON validity**: Validate every created/modified `plugin.json`, `mcp_config.json`, and `hooks.json`.
2. **CLI validation (if `agy` exists)**: Run `agy plugin validate --strict <plugin-dir>` for each installed plugin.
3. **Skill self-check**:
   - If `literature-review` was installed: run `python3 <target>/scripts/self_check.py` (or `python` on Windows).
   - If `apple-design` was installed: verify `SKILL.md`, `LICENSE`, and `UPSTREAM.md` are present and non-empty.
4. **Context viewer**: Remind the user to run `node cli.js status` after manually restarting Antigravity Desktop.
5. **Network guardian** (if installed): run the `verifyChecks` in `manifest.json` — `agy-guardian status` shows a healthy pinned node; Antigravity's `language_server` connections end in `Antigravity > <node>`; the failover drill (`agy-guardian run --once --dry-run -v --inject-fail <current-node>`) picks a different node. A quiet idle app is **not** proof — ask the user to run a multi-minute agent task and compare the `stream reading error` count before/after.
6. **Secret hygiene** (if you changed or committed anything in this repository): `python3 tools/check-no-secrets.py` must print `clean`.

---

## Phase 4 — Final Report & Rollback Handoff

Summarize clearly for the user:
- Installed / updated / skipped modules with exact filesystem paths.
- Verification results (pass / warning / manual step remaining).
- Activation reminder:
  - Open **Customizations → Installed** in Antigravity and start a **new session** for Skills / MCP / Hooks to take effect.
  - Manually quit and reopen Antigravity Desktop if `antigravity-context-viewer` ASAR patch was applied.
  - After `agy-net-guardian`: start a **new** Antigravity session; no app restart needed. Give the playbook's report template (diagnosis, path, findings, change + backup paths, verification, rollback, what is *not* fixed or unverified).
- Point to [`docs/app-settings-guide.md`](docs/app-settings-guide.md) for optional GUI tuning and [`docs/troubleshooting.md`](docs/troubleshooting.md) for one-step rollback instructions.
