# Antigravity Desktop & CLI Experience Optimization Guide

Some of the highest-impact Antigravity ergonomics live inside the **App Settings UI** (`~/.gemini/config/config.json`, which Antigravity protects from external agent edits) and CLI settings (`~/.gemini/antigravity-cli/settings.json`). Use this checklist to tune your client alongside the modules in `made-in-heaven`.

## 1. Execution & Safety Balance (Settings → Agent & Permissions)

| Setting | Recommended Choice | Why |
| :--- | :--- | :--- |
| **Terminal Sandbox** | **Enabled** globally; override per trusted project if needed | Keeps daily commands safe without constant prompts |
| **Tool Execution Policy** | `proceed-in-sandbox` (or `request-review` for untrusted repos) | Smooth flow inside sandbox while still gating destructive host actions |
| **Non-Workspace File Access** | `ask` | Prevents accidental edits outside the active repository |
| **Internet Access Policy** | `ask` (or project-scoped allow) | Balances safety with package installs and doc lookups |

## 2. Context & Performance Hygiene

- **Keep Rules Lean**: Antigravity caps individual rule files at 24 KB and shares a 20,000-token budget across global rules. Prefer installing only the plugins/rules you actively use and toggle unused plugins off under **Customizations → Installed**.
- **Use `/compact` Proactively**: In long sessions (~150k+ tokens or 15+ heavy turns), run `/compact` or open a new session to avoid slow TTFT and keep prompt cache warm.
- **Pair with `agy-fast`**: Installing `agy-fast` batches multi-query searches, multi-file edits, and parallel test checks into single tool calls, drastically reducing wall-clock latency.
- **Keep MCP Tools Intentional**: Every enabled eager MCP tool consumes prompt tokens on every turn. Disable project-specific MCP plugins when not working on those stacks.

## 3. Daily Productivity Features Worth Enabling

- **System Notifications**: Turn on task-completion notifications in **Settings → Notifications** when delegating long refactors or subagents.
- **Project-Level Overrides**: Use `.agents/` inside team repositories (`skills.json`, `plugins.json`, `AGENTS.md`) instead of putting repo-specific instructions into global `~/.gemini/config/`.
- **Useful Built-in Slash Commands**:
  - `/plan` — structured planning before multi-file implementation
  - `/grill-me` — interactive requirement alignment before coding
  - `/compact` — summarize context and reclaim token headroom
  - `/schedule` — recurring checks or delayed timers
  - `/learn` — persist recurring workflow corrections cleanly

## 4. Antigravity CLI (`agy`) Quick Tips

- Configuration file: `~/.gemini/antigravity-cli/settings.json`
- Validate any custom plugin strictly before restarting Desktop:
  ```bash
  agy plugin validate --strict ~/.gemini/config/plugins/<plugin-name>
  ```
- Inspect live docs directly in Markdown format:
  - Index: `https://antigravity.google/llms.txt`
  - Plugins: `https://antigravity.google/docs/plugins.md`
  - Hooks: `https://antigravity.google/docs/hooks.md`
