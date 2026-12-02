<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="assets/banner-light.svg" />
  <img src="assets/banner-light.svg" alt="made-in-heaven — Agent-First Environment & Skill Kit for Google Antigravity" width="100%" />
</picture>

<br />

[![Agent-First](https://img.shields.io/badge/Agent--First-One--Prompt%20Setup-0284C7?style=flat-square&labelColor=0F172A)](#quick-start-for-agents)
[![Modules](https://img.shields.io/badge/Modules-6%20Curated-10B981?style=flat-square&labelColor=0F172A)](#module-catalog)
[![Platforms](https://img.shields.io/badge/Platform-Linux%20%7C%20macOS%20%7C%20Windows-64748B?style=flat-square&labelColor=0F172A)](INSTALL.md)
[![Non-Destructive](https://img.shields.io/badge/Install-Zero%20Overwrite-22C55E?style=flat-square&labelColor=0F172A)](#safety--non-destructive-design)
[![License: MIT](https://img.shields.io/badge/License-MIT-38BDF8?style=flat-square&labelColor=0F172A)](LICENSE)

**English** · [简体中文](README.zh-CN.md) · [Quick Start](#quick-start-for-agents) · [Module Catalog](#module-catalog) · [Architecture](#how-it-works) · [Agent Protocol](AGENTS.md) · [App Settings Guide](docs/app-settings-guide.md)

</div>

---

**`made-in-heaven`** is an **agent-first, modular enhancement kit** for **Google Antigravity** (Desktop 2.0, CLI `agy`, and IDE). Instead of maintaining brittle install scripts or hand-copying dotfiles across machines, it pairs a machine-readable [`manifest.json`](manifest.json) with a strict 5-phase [`AGENTS.md`](AGENTS.md) protocol—so **any Antigravity Agent can inspect your environment, present an interactive checklist, and safely install only the modules you want**.

| One-Prompt Onboarding | Hybrid Clean Licensing | Isolated Plugin Namespaces | Cross-Platform Ready |
| :---: | :---: | :---: | :---: |
| **Copy → Paste → Select**<br><sub>Agent probes, installs & verifies</sub> | **Bundled + Upstream**<br><sub>Preserves all MIT notices & origins</sub> | **Zero Overwrite**<br><sub>Toggle cleanly in Antigravity UI</sub> | **Linux · macOS · Windows**<br><sub>Auto-detects `~/.gemini/config`</sub> |

---

## Quick Start for Agents

You don't need to clone or configure files manually. Copy **any prompt** below and send it directly to your **Antigravity Agent**:

### Option 1 — Interactive Menu Setup *(Recommended)*

```text
Read https://github.com/epsilon10111/made-in-heaven/blob/main/AGENTS.md and manifest.json.
First probe my OS, runtime toolchain, and existing Antigravity plugins without modifying anything.
Then show me an interactive checklist of available modules so I can choose what to install, apply them incrementally without overwriting my existing setup, and verify every installed item.
```

### Option 2 — Install Specific Modules Directly

```text
Follow AGENTS.md and manifest.json from https://github.com/epsilon10111/made-in-heaven to install only `agy-fast`, `literature-review`, and `apple-design` into my Antigravity environment, then verify the installation.
```

### Option 3 — Fix Disconnects Behind a Proxy *(`Agent execution terminated due to error`)*

```text
Read https://github.com/epsilon10111/made-in-heaven/blob/main/docs/network-debugging-playbook.md and AGENTS.md.
My Antigravity agents keep failing with "Agent execution terminated due to error" while I use a proxy.
Diagnose read-only first (do not print or send my subscription links or node credentials anywhere), tell me what you find,
and only after I approve the plan install the `agy-net-guardian` module and verify it.
```

> [!TIP]
> **Already cloned locally?** Just open this folder in Antigravity and say:
> *"Read `AGENTS.md` and `manifest.json` in this repo and walk me through setting up my Antigravity environment."*

---

## How It Works

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/architecture-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="assets/architecture-light.svg" />
    <img src="assets/architecture-light.svg" alt="Agent-First Modular Installation Architecture" width="100%" />
  </picture>
</p>

1. **Preflight Probe**: Detects OS, Node.js / Python / Git / `agy` CLI versions, and already-installed plugins in `~/.gemini/config/plugins/`.
2. **Interactive Selection**: Shows what is installed vs. available, flags missing prerequisites, and asks you to pick modules.
3. **Incremental Namespaced Install**: Installs bundled skills under `made-in-heaven-skills/` and pulls third-party tools from their official upstreams.
4. **Verification & Handoff**: Validates JSON manifests, runs built-in self-checks, and provides exact activation & rollback instructions.

---

## Module Catalog

### Performance & Latency

| Module | Source | What It Brings | Prerequisites | Impact / Risk |
| :--- | :---: | :--- | :---: | :---: |
| **[`agy-fast`](modules/upstream/agy-fast.md)** | `Upstream` · [INK-Q/agy-fast](https://github.com/INK-Q/agy-fast) (MIT) | **5 Eager MCP tools** (`batch_search`, `apply_edits`, `read_slices`, `quick_outline`, `run_checks`) + `<50ms` `SessionStart` snapshot hook to reduce tool-call latency and token consumption | Node.js ≥ 20 | Zero client patching · New session |

### Curated Workflow Skills

| Module | Source | What It Brings | Prerequisites | Impact / Risk |
| :--- | :---: | :--- | :---: | :---: |
| **[`literature-review`](modules/skills/literature-review/SKILL.md)** | `Bundled` (MIT) | Source-faithful **offline HTML literature review builder** (Python stdlib only): inline green citations, per-claim evidence sidebar, zoomable original figures, and line-by-line manuscript view | Python ≥ 3.10 | Zero client patching · New session |
| **[`apple-design`](modules/skills/apple-design/SKILL.md)** | `Bundled` · [emilkowalski/skills](https://github.com/emilkowalski/skills/blob/main/skills/apple-design/SKILL.md) (MIT) | Apple WWDC **fluid interface & physical motion guidelines** for the web (interruptible springs, damping/response values, velocity handoff, rubber-banding, optical typography, reduced-motion). Original [`LICENSE`](modules/skills/apple-design/LICENSE) & [`UPSTREAM.md`](modules/skills/apple-design/UPSTREAM.md) preserved | None | Zero client patching · New session |
| **[`visual-explainer`](modules/upstream/visual-explainer.md)** | `Upstream` · [nicobailon/visual-explainer](https://github.com/nicobailon/visual-explainer) (MIT) | Self-contained **HTML visual explanations** for system architectures, code diffs, plan reviews, comparison tables, slide decks, and animated steppers | Git · Node.js ≥ 20 | Zero client patching · New session |

### Desktop Client UX Enhancements *(Optional)*

| Module | Source | What It Brings | Prerequisites | Impact / Risk |
| :--- | :---: | :--- | :---: | :---: |
| **[`antigravity-context-viewer`](modules/upstream/antigravity-context-viewer.md)** | `Upstream` · [elviscjn-cjn/antigravity-context-viewer](https://github.com/elviscjn-cjn/antigravity-context-viewer) (MIT) | Desktop **context window meter**, model quota ring, tokens/sec speed tracker, usage heatmap, and optional Simplified Chinese UI localization | Git · Node.js ≥ 22.4 | Desktop ASAR patch (Win/Linux) or patchless CDP `watch` (macOS) · Manual restart |

### Network Stability *(Optional · only if you hit disconnects behind a proxy)*

| Module | Source | What It Brings | Prerequisites | Impact / Risk |
| :--- | :---: | :--- | :---: | :---: |
| **[`agy-net-guardian`](modules/network/agy-net-guardian/GUIDE.md)** | `Bundled` (MIT) | Fixes **`Agent execution terminated due to error`** behind a proxy. A dedicated Antigravity-only proxy group over *all* your subscription's nodes + a guardian that probes the **real auth + inference endpoints**, learns from `language_server.log`, measures which nodes cut idle streams, and fails over in seconds. **Subscription-agnostic** (no node names or credentials stored) — switch provider and it adapts. Diagnosis workflow for agents: [`docs/network-debugging-playbook.md`](docs/network-debugging-playbook.md) | Python ≥ 3.8 · a mihomo-based client (Clash Verge Rev automated) · PyYAML for `deep-profile` | Edits the client's merge config (backed up) + user service · **explicit consent** · Linux tested |

---

## Safety & Non-Destructive Design

- **Zero Personal Rule Lock-In**: No opinionated personal language rules, private repo paths, or secrets are bundled into this repository.
- **No Overwriting Existing Plugins**: Bundled skills are grouped under the dedicated `made-in-heaven-skills` namespace so they never collide with your own plugins or rules.
- **Clean One-Step Rollback**: Every module can be disabled in Antigravity **Customizations → Installed** or cleanly removed without leaving residue. See [`docs/troubleshooting.md`](docs/troubleshooting.md).
- **Respects System Boundaries**: Never kills a live Antigravity Desktop process from inside an active chat and never tampers with protected `config.json` files.
- **Your Proxy Secrets Stay Yours**: The network module never reads, prints, stores or uploads subscription links or node credentials, and [`tools/check-no-secrets.py`](tools/check-no-secrets.py) blocks them (and your username/paths) from ever reaching a commit — it builds a deny-list from *your own* proxy client config and searches the repo for it.
- **Network Changes Need Consent**: Agents must show a read-only plan first; every edited file is backed up, configs are validated before the live reload, and `--uninstall` restores everything.

---

<details>
<summary><strong>Repository Structure</strong></summary>

```text
made-in-heaven/
├── README.md                          # English homepage (this page)
├── README.zh-CN.md                    # Simplified Chinese homepage
├── AGENTS.md                          # 5-phase Agent installation & verification protocol
├── INSTALL.md                         # Manual cross-platform setup reference
├── manifest.json                      # Machine-readable module registry
├── THIRD_PARTY_NOTICES.md             # Upstream licenses & attributions
├── assets/                            # Adaptive light/dark SVG banners & diagrams
├── modules/
│   ├── skills/
│   │   ├── literature-review/         # Offline HTML literature review generator
│   │   └── apple-design/              # Fluid UI skill + preserved MIT LICENSE & UPSTREAM.md
│   ├── network/
│   │   └── agy-net-guardian/          # Antigravity-only proxy guardian (installer, daemon, offline tests)
│   │       ├── GUIDE.md               #   module card: install, config, selection logic, platform notes
│   │       ├── install.py             #   read-only plan → --apply → --uninstall
│   │       ├── bin/agy-guardian       #   the guardian (stdlib only)
│   │       ├── templates/             #   systemd user-service template
│   │       └── tests/                 #   fake-controller + isolated-mihomo tests, scanner tests
│   └── upstream/
│       ├── agy-fast.md                # Declarative setup card for INK-Q/agy-fast
│       ├── visual-explainer.md        # Declarative setup card for nicobailon/visual-explainer
│       └── antigravity-context-viewer.md # Declarative setup card + safety notes
├── tools/
│   └── check-no-secrets.py            # Pre-commit scanner: proxy credentials, subscription links, personal paths
└── docs/
    ├── app-settings-guide.md          # Recommended Desktop & CLI ergonomic settings
    ├── network-debugging-playbook.md  # Agent workflow for diagnosing & fixing proxy-related Antigravity failures
    └── troubleshooting.md             # Cross-platform FAQ & clean rollback commands
```

</details>

<details>
<summary><strong>Manual Setup, App Settings & Troubleshooting</strong></summary>

- **Manual Installation (Linux / macOS / Windows)**: [`INSTALL.md`](INSTALL.md)
- **Recommended Antigravity Desktop & CLI Settings**: [`docs/app-settings-guide.md`](docs/app-settings-guide.md)
- **Troubleshooting & Rollback Commands**: [`docs/troubleshooting.md`](docs/troubleshooting.md)
- **Network debugging playbook for agents (proxy / disconnects)**: [`docs/network-debugging-playbook.md`](docs/network-debugging-playbook.md)

</details>

---

## License & Attributions

This repository is released under the **[MIT License](LICENSE)**. Third-party projects and redistributed skills retain their original licenses and copyright notices—see [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) for full details.
