<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="assets/banner-light.svg" />
  <img src="assets/banner-dark.svg" alt="MADE IN HEAVEN — Cyber-Pixel Agent-First Kit for Google Antigravity" width="100%" />
</picture>

<br />

[![Agent-First](https://img.shields.io/badge/agent--first-one--prompt%20setup-8B75E6?style=flat-square&labelColor=161B22)](#01--one-prompt-agent-setup)
[![Modules](https://img.shields.io/badge/modules-curated-7C68D4?style=flat-square&labelColor=161B22)](#03--module-matrix)
[![Install](https://img.shields.io/badge/install-zero%20overwrite-6E5CC2?style=flat-square&labelColor=161B22)](#04--guardrails--privacy)
[![Platforms](https://img.shields.io/badge/os-linux%20%7C%20macos%20%7C%20windows-6353B0?style=flat-square&labelColor=161B22)](INSTALL.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-5A4B9E?style=flat-square&labelColor=161B22)](LICENSE)

**English** · [简体中文](README.zh-CN.md) · [Quick Start](#01--one-prompt-agent-setup) · [Pipeline](#02--execution-pipeline) · [Modules](#03--module-matrix) · [Safety](#04--guardrails--privacy) · [AGENTS.md](AGENTS.md)

</div>

---

**`made-in-heaven`** is an **agent-first, modular kit** for **Google Antigravity** (`Desktop 2.0` · `agy CLI` · `IDE`).

No brittle shell dotfiles. No blind overwrites. Drop one prompt into your Antigravity Agent—it reads [`AGENTS.md`](AGENTS.md) + [`manifest.json`](manifest.json), probes your machine read-only, shows an interactive checklist, installs only what you pick into isolated plugin namespaces, and verifies every module.

| `01 // ONBOARDING` | `02 // LICENSING` | `03 // ISOLATION` | `04 // TARGETS` |
| :---: | :---: | :---: | :---: |
| **One-Prompt Setup**<br><sub>Probe → Pick → Install → Verify</sub> | **Hybrid & Clean**<br><sub>Bundled + Upstream · MIT preserved</sub> | **Zero Overwrite**<br><sub>Toggle per-plugin in Antigravity UI</sub> | **Linux · macOS · Win**<br><sub>Auto-resolves `~/.gemini/config`</sub> |

---

## 01 // ONE-PROMPT AGENT SETUP

Copy **any prompt** below and paste it directly into your **Antigravity Agent**:

### `[MODE A]` Interactive Menu *(Recommended)*

```text
Read https://github.com/epsilon10111/made-in-heaven/blob/main/AGENTS.md and manifest.json.
First probe my OS, runtime toolchain, and existing Antigravity plugins without modifying anything.
Then show me an interactive checklist of available modules so I can choose what to install, apply them incrementally without overwriting my existing setup, and verify every installed item.
```

### `[MODE B]` Direct Selective Install

```text
Follow AGENTS.md and manifest.json from https://github.com/epsilon10111/made-in-heaven to install only `agy-fast`, `literature-review`, and `apple-design` into my Antigravity environment, then verify the installation.
```

### `[MODE C]` Fix Proxy Disconnects *(`Agent execution terminated due to error`)*

```text
Read https://github.com/epsilon10111/made-in-heaven/blob/main/docs/network-debugging-playbook.md and AGENTS.md.
My Antigravity agents keep failing with "Agent execution terminated due to error" while I use a proxy.
Diagnose read-only first (do not print or send my subscription links or node credentials anywhere), tell me what you find,
and only after I approve the plan install the `agy-net-guardian` module and verify it.
```

> [!TIP]
> **Already cloned locally?** Open this repo in Antigravity and tell it:
> *"Read `AGENTS.md` and `manifest.json` in this repo and walk me through setting up my Antigravity environment."*

---

## 02 // EXECUTION PIPELINE

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/architecture-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="assets/architecture-light.svg" />
    <img src="assets/architecture-dark.svg" alt="Agent-First Modular Installation Pipeline" width="100%" />
  </picture>
</p>

1. **`PROBE`** — Reads OS, Node / Python / Git / `agy` versions, and `~/.gemini/config/plugins/` without touching disk.
2. **`SELECT`** — Displays installed vs. available modules, flags missing runtimes, waits for explicit user picks.
3. **`INSTALL`** — Places bundled skills in `made-in-heaven-skills/`; pulls upstream tools from official repos.
4. **`VERIFY`** — Validates JSON manifests, runs `agy plugin validate --strict` & built-in self-tests, outputs rollback commands.

---

## 03 // MODULE MATRIX

### `[PERF]` Latency & Quota Acceleration

| Module | Source | Capability | Runtime | Impact |
| :--- | :---: | :--- | :---: | :---: |
| **[`agy-fast`](modules/upstream/agy-fast.md)** | `UPSTREAM`<br>[INK-Q/agy-fast](https://github.com/INK-Q/agy-fast) · MIT | **5 eager local MCP tools** (`batch_search`, `apply_edits`, `read_slices`, `quick_outline`, `run_checks`) + `<50ms` `SessionStart` snapshot hook | Node ≥ 20 | Zero patch · New session |

### `[SKILLS]` Curated Workflows

| Module | Source | Capability | Runtime | Impact |
| :--- | :---: | :--- | :---: | :---: |
| **[`literature-review`](modules/skills/literature-review/SKILL.md)** | `BUNDLED`<br>MIT | Source-faithful **offline HTML literature review builder** (stdlib Python): inline green citations, per-claim evidence drawer, zoomable figures, line-synced manuscript | Python ≥ 3.10 | Zero patch · New session |
| **[`apple-design`](modules/skills/apple-design/SKILL.md)** | `BUNDLED`<br>[emilkowalski/skills](https://github.com/emilkowalski/skills/blob/main/skills/apple-design/SKILL.md) · MIT | Apple WWDC **fluid interface & spring physics rules** for the web (interruptible springs, velocity handoff, rubber-banding, optical type). Original [`LICENSE`](modules/skills/apple-design/LICENSE) & [`UPSTREAM.md`](modules/skills/apple-design/UPSTREAM.md) preserved | None | Zero patch · New session |
| **[`visual-explainer`](modules/upstream/visual-explainer.md)** | `UPSTREAM`<br>[nicobailon/visual-explainer](https://github.com/nicobailon/visual-explainer) · MIT | Self-contained **HTML visual explanations**: architecture SVGs, diff/plan reviews, comparison tables, slide decks & animated steppers | Git · Node ≥ 20 | Zero patch · New session |

### `[DESKTOP]` Client Telemetry & UI *(Opt-In)*

| Module | Source | Capability | Runtime | Impact |
| :--- | :---: | :--- | :---: | :---: |
| **[`antigravity-context-viewer`](modules/upstream/antigravity-context-viewer.md)** | `UPSTREAM`<br>[elviscjn-cjn/antigravity-context-viewer](https://github.com/elviscjn-cjn/antigravity-context-viewer) · MIT | Desktop **context window meter**, model quota ring, tokens/sec telemetry, activity heatmap & optional Simplified Chinese UI localization | Git · Node ≥ 22.4 | ASAR patch (Win/Linux) or patchless `watch` (macOS) · Manual restart |
| **[`agy-net-pill`](modules/desktop-ux/agy-net-pill/GUIDE.md)** | `BUNDLED`<br>MIT | **Title-bar capsule** showing the proxy exit `agy-net-guardian` uses right now (green / amber / red, latency, hover for health and shunned exits). Reads one whitelisted status file — no network, no IPC, no port. Styled like the context meter | Node ≥ 18 · `agy-net-guardian` ≥ 1.3.0 | Backed-up `app.asar` patch, one-command restore · **explicit consent** · Manual restart · Linux tested |
| **[`agy-chat-file-reveal`](modules/desktop-ux/agy-chat-file-reveal/GUIDE.md)** | `BUNDLED`<br>MIT | Native **right-click "Reveal in File Manager"** & path-copy menu for edited files, diff headers, and `file://` links inside the chat window (`Alt + Right-Click` override supported). Reuses built-in `electronNative` APIs — no new IPC, no preload edit, no polling | Node ≥ 18 | Backed-up `app.asar` patch, precision `--uninstall` · **explicit consent** · Manual restart · Linux tested |

### `[NET]` Proxy Stability *(Opt-In · Disconnects Only)*

| Module | Source | Capability | Runtime | Impact |
| :--- | :---: | :--- | :---: | :---: |
| **[`agy-net-guardian`](modules/network/agy-net-guardian/GUIDE.md)** | `BUNDLED`<br>MIT | Fixes **`Agent execution terminated due to error`** behind a proxy. Dedicated Antigravity proxy group over all subscription nodes + guardian probing real auth & inference endpoints, learning from `language_server.log`, measuring idle-stream survival & failing over in seconds. **Subscription-agnostic** (zero credentials stored). Playbook: [`docs/network-debugging-playbook.md`](docs/network-debugging-playbook.md) | Python ≥ 3.8 · mihomo client (Clash Verge Rev automated) · PyYAML for `deep-profile` | Edits merge config (backed up) + user service · **explicit consent** · Linux tested |

---

## 04 // GUARDRAILS & PRIVACY

- **`NO PERSONAL LOCK-IN`** — Zero opinionated language rules, private workspace paths, or credentials inside this repo.
- **`ISOLATED NAMESPACES`** — Bundled skills live in `made-in-heaven-skills/` and never touch your existing plugins or rules.
- **`ONE-STEP ROLLBACK`** — Toggle any plugin off in **Customizations → Installed** or run the clean uninstall commands in [`docs/troubleshooting.md`](docs/troubleshooting.md).
- **`SYSTEM BOUNDARIES`** — Never force-kills a live Antigravity Desktop process from inside chat; never edits protected `config.json`.
- **`ZERO SECRET LEAKS`** — [`tools/check-no-secrets.py`](tools/check-no-secrets.py) builds a local deny-list from your proxy client and blocks subscription URLs, node credentials, and personal paths before commit.
- **`CONSENT BEFORE NET EDITS`** — Network changes always start read-only, back up every touched file, validate with `mihomo -t`, and revert cleanly via `--uninstall`.

---

<details>
<summary><code>[+] REPOSITORY TREE</code></summary>

```text
made-in-heaven/
├── README.md                          # English homepage (this page)
├── README.zh-CN.md                    # Simplified Chinese homepage
├── AGENTS.md                          # 5-phase Agent installation & verification protocol
├── INSTALL.md                         # Manual cross-platform setup reference
├── manifest.json                      # Machine-readable module registry
├── THIRD_PARTY_NOTICES.md             # Upstream licenses & attributions
├── assets/                            # Cyber-purple pixel SVG banners & flow diagrams (dark/light)
├── modules/
│   ├── skills/
│   │   ├── literature-review/         # Offline HTML literature review generator
│   │   └── apple-design/              # Fluid UI skill + preserved MIT LICENSE & UPSTREAM.md
│   ├── desktop-ux/
│   │   ├── agy-net-pill/              # Title-bar proxy-exit capsule (installer, main + renderer parts, offline tests)
│   │   └── agy-chat-file-reveal/      # Right-click "Reveal in File Manager" for chat edited files (installer, main + renderer, tests)
│   ├── network/
│   │   └── agy-net-guardian/          # Antigravity-only proxy guardian (installer, daemon, offline tests)
│   │       ├── GUIDE.md               #   module card: install, config, selection logic, platform notes
│   │       ├── install.py             #   read-only plan → --apply → --uninstall
│   │       ├── bin/agy-guardian       #   the guardian (stdlib only)
│   │       ├── templates/             #   systemd user-service template
│   │       └── tests/                 #   fake-controller + isolated-mihomo + scanner tests
│   └── upstream/
│       ├── agy-fast.md                # Declarative setup card for INK-Q/agy-fast
│       ├── visual-explainer.md        # Declarative setup card for nicobailon/visual-explainer
│       └── antigravity-context-viewer.md # Declarative setup card + safety notes
├── tools/
│   └── check-no-secrets.py            # Pre-commit scanner: proxy credentials, subscription links, personal paths
└── docs/
    ├── app-settings-guide.md          # Recommended Desktop & CLI ergonomic settings
    ├── network-debugging-playbook.md  # Agent workflow for diagnosing & fixing proxy-related failures
    └── troubleshooting.md             # Cross-platform FAQ & clean rollback commands
```

</details>

<details>
<summary><code>[+] MANUAL INSTALL, APP SETTINGS &amp; DOCS</code></summary>

- **Manual Installation (Linux / macOS / Windows)**: [`INSTALL.md`](INSTALL.md)
- **Recommended Antigravity Desktop & CLI Settings**: [`docs/app-settings-guide.md`](docs/app-settings-guide.md)
- **Troubleshooting & Rollback Commands**: [`docs/troubleshooting.md`](docs/troubleshooting.md)
- **Network Debugging Playbook (Proxy / Disconnects)**: [`docs/network-debugging-playbook.md`](docs/network-debugging-playbook.md)

</details>

---

## CONTRIBUTING

PRs for new curated skills, upstream module cards, and Antigravity workflow improvements are welcome! Add your module entry to [`manifest.json`](manifest.json) (preserving original licenses & upstream links), enable the pre-commit scanner (`git config core.hooksPath .githooks`), and make sure `python3 tools/check-no-secrets.py` reports `clean` before opening a PR.

## LICENSE & ATTRIBUTIONS

Released under the **[MIT License](LICENSE)**. Upstream modules and redistributed skills keep their original licenses, copyright notices, and repository paths — see [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
