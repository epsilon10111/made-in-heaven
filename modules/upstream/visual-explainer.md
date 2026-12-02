# `visual-explainer` — Self-Contained HTML Diagrams, Reviews & Decks

> **Upstream**: [nicobailon/visual-explainer](https://github.com/nicobailon/visual-explainer) · **License**: MIT · **Category**: Visualization & Presentation Skill · **Invasiveness**: Zero client patching (Skill / optional MCP)

## What It Adds to Antigravity

- Turns complex architectures, code diffs, implementation plans, tables, and technical concepts into **self-contained HTML visual explanations** (hand-drawn SVG diagrams, interactive steppers, small multiples, slide decks, and optional narrated videos).
- Ships a structured design kit (`references/kit.md`, `references/diagrams.md`, `references/style-guide.md`, `references/motion.md`) plus an automated local renderer (`kit/render.mjs`) and optional stdio MCP server (`mcp/server.mjs`).

## Prerequisites

- **Git** and **Node.js >= 20**.
- Optional: `playwright-core` (for browser-based render checks and slide/video export).

## Cross-Platform Installation

### Option A — Via Antigravity CLI (if `agy` is installed)

```bash
agy plugin install https://github.com/nicobailon/visual-explainer
```

### Option B — Manual / Agent Clone into Antigravity Plugins Directory

Install as a standalone Antigravity plugin so it can be toggled independently in **Customizations → Installed**:

1. Clone the upstream repository into a temporary folder:
   ```bash
   git clone --depth 1 https://github.com/nicobailon/visual-explainer.git /tmp/visual-explainer-src
   ```
2. Determine the plugin directory inside the repo:
   - If `plugins/visual-explainer/SKILL.md` exists, use `plugins/visual-explainer/`.
   - Otherwise, locate the directory containing `SKILL.md`.
3. Copy the skill folder into:
   - **Linux / macOS**: `~/.gemini/config/plugins/visual-explainer/skills/visual-explainer/`
   - **Windows**: `%USERPROFILE%\.gemini\config\plugins\visual-explainer\skills\visual-explainer\`
4. Create `~/.gemini/config/plugins/visual-explainer/plugin.json`:
   ```json
   {
     "name": "visual-explainer",
     "displayName": "Visual Explainer",
     "version": "0.15.0",
     "description": "Generate self-contained HTML visual explanations for systems, diffs, plans, and data.",
     "repository": "https://github.com/nicobailon/visual-explainer",
     "license": "MIT"
   }
   ```
5. *(Optional, for local render checking)* Install Node dependencies inside the skill directory:
   ```bash
   cd ~/.gemini/config/plugins/visual-explainer/skills/visual-explainer
   npm install --no-package-lock
   ```

## Verification

- Verify `plugin.json` is valid JSON and `skills/visual-explainer/SKILL.md` exists.
- Start a new Antigravity session and confirm `visual-explainer` appears in **Customizations → Installed** and the active skills list.

## Uninstall / Rollback

Remove the `~/.gemini/config/plugins/visual-explainer/` directory (or disable it in **Customizations → Installed**).
