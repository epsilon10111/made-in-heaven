# `agy-net-guardian` — Keep Antigravity's Network Path Alive Behind a Proxy

> **Source**: Bundled (this repository, MIT) · **Category**: Network Stability · **Invasiveness**: Edits your proxy client's merge config + installs a user service (explicit consent required) · **Platforms**: Linux + Clash Verge Rev (tested) · macOS paths supported (untested) · Windows: manual (see below)

## The Problem It Solves

Behind a proxy, Antigravity agents die mid-task with **`Agent execution terminated due to error`**. In
`language_server.log` this is `stream reading error: unexpected EOF` followed by `run.go … attempt N failed, retrying`.
Root cause in the field: a streaming connection to Google is silently cut by a proxy node or its CDN front-end
(typical for WebSocket-over-CDN nodes: idle ~60 s), or a node reaches the *inference* endpoint but blocks the
*auth* endpoint (the app then exits at startup after `oauth2/v2/userinfo … EOF`). Health checks against
`generate_204` cannot see either failure. Nodes also flap, so a fixed "best node" is never stable.

## What It Adds

| Piece | What it does |
| :--- | :--- |
| **Proxy group `Antigravity`** (mihomo `fallback`, `include-all`) | Contains *every* node of whatever subscription is active, minus info pseudo-nodes ("traffic left", "expires"). Switching subscriptions needs no edits. |
| **Routing rules** (prepended) | Antigravity's processes (path derived from your running install) + `language_server` + the three Google endpoints go to that group. Everything else on your machine is untouched. UDP/443 to those endpoints is rejected so the client falls back to TCP. |
| **`agy-guardian`** (single Python file, stdlib only) | Probes every node against the **real auth + inference endpoints**; tails `language_server.log`; on a mid-stream failure penalises the node (exponential, persisted), fails over, and kills only Antigravity's connections on the bad node so they redial instantly. Ranks nodes by measured idle-survival, then your optional `order`, then latency. Releases its pin on exit. |
| **`deep-profile`** | Starts a throw-away mihomo, holds an idle TLS connection to Google through each node (cap 165 s) and records which nodes cut idle streams. Nodes that survive are preferred forever (until the subscription changes). |
| **systemd user service** (Linux) | Starts at login, restarts on crash. If it is down, the `fallback` group still protects you (degraded: slower, no log feedback). |

## Prerequisites

- A **mihomo-based client with its external controller enabled** (Clash Verge Rev is automated; Clash Party / FlClash /
  bare mihomo work with `--controller http://127.0.0.1:PORT --secret …` but you paste the printed block yourself).
- Python ≥ 3.8. `deep-profile` additionally needs PyYAML (`python3 -m pip install --user pyyaml`).
- Antigravity routed through the proxy (TUN mode, or the process honouring the proxy). **Verify, do not assume** — see
  [`docs/network-debugging-playbook.md`](../../../docs/network-debugging-playbook.md) step 3.

## Install (agent: follow `AGENTS.md` Phase 2-E; always show the plan and get consent first)

```bash
# 1. read-only plan: detects controller, Verge dir, Antigravity install; changes nothing
python3 modules/network/agy-net-guardian/install.py

# 2. after the user approves the plan
python3 modules/network/agy-net-guardian/install.py --apply

# 3. measure which nodes cut idle streams (~3 min, uses an isolated mihomo, does not touch your live proxy)
agy-guardian deep-profile
agy-guardian status
```

`--apply` backs up every file it edits (`*.mih-backup-<timestamp>`), validates the new config with `mihomo -t`
before touching the live one, hot-reloads mihomo, and restores the original if the reload fails. It stops with a
`CONFLICT` (exit 2) instead of editing when your merge file already defines `prepend-rules` / `prepend-proxy-groups`
(YAML cannot repeat a key — merge the printed block by hand) or when a group with the same name already exists
(use `--group <other-name>`).

Useful flags: `--group NAME`, `--controller URL`, `--secret S`, `--verge-dir DIR`, `--merge-file FILE`,
`--profile-merge` (per-subscription merge instead of the global one — *not recommended*: lost when you switch
subscription), `--no-hot-apply`, `--no-service`, `--bin-dir`, `--unit-dir`.

## Daily Use

```bash
agy-guardian status                      # group, current node, per-node tier / strikes / idle-survival, recent events
agy-guardian profile                     # one-shot probe table of every node (auth/inference latency, 3 rounds)
agy-guardian run --dry-run --once -v     # what would it decide right now? (changes nothing)
agy-guardian release                     # drop the pin; the client's own fallback takes over
journalctl --user -u agy-guardian -n 30 --no-pager -o cat
```

Local config (never committed): `~/.config/agy-net-guardian/config.json` (macOS: `~/Library/Application Support/agy-net-guardian/`,
Windows: `%APPDATA%\agy-net-guardian\`). State: `~/.local/state/agy-net-guardian/state.json`.

| Key | Default | Meaning |
| :--- | :--- | :--- |
| `controller`, `secret` | auto-detect | `unix:/path.sock` or `http://127.0.0.1:9097`; secret if your client set one |
| `group` | `Antigravity` | the one group this tool owns |
| `order` | `[]` | optional priority list of node names (e.g. your preferred region) |
| `probe_urls` | tokeninfo + daily-cloudcode | both must answer for a node to be healthy |
| `process_match` | `["antigravity"]` | substrings of the process path whose connections may be killed on failover |
| `ignore_nodes_regex` | info-node words | pseudo-nodes excluded from probing and selection |
| `penalty_seconds` / `penalty_max_seconds` | 90 / 21600 | exponential back-off for repeat offenders |
| `kill_connections` | `true` | kill Antigravity's connections on a bad node at failover |

## How Selection Works (so you can predict it)

1. A node is **healthy** only if the last two probes of *both* endpoints succeeded.
2. Nodes with a recent log-reported failure are **penalised** (90 s, doubling per strike in 24 h, cap 6 h).
3. Among eligible nodes: **tier** (0 = proved idle-survival ≥ 140 s, 1 = unknown, 2 = cuts idle < 120 s; +3 if struck in
   the last 24 h) → your `order` → lowest latency.
4. It **stays** on a healthy current node, and only moves to a better tier after that node has a full run of good probes
   (no flapping). Failover from a bad node is immediate.
5. No healthy node at all → it releases its pin and the client's `fallback` decides.
6. Antigravity's own errors caused by *our* connection kill are ignored for 6 s (no cascade).

## Adapting to a Different Subscription

Nothing in the repository mentions node names. After switching or refreshing a subscription: confirm the group still
lists nodes (`agy-guardian status`), then re-run `agy-guardian deep-profile` (stale entries are pruned). If the
subscription's nodes live only in `proxy-providers`, the group still works (`include-all`), but `deep-profile` can only
test nodes defined under `proxies:`; the guardian then learns from probes and failures instead.

## Platform Notes

| Platform | Status |
| :--- | :--- |
| Linux + Clash Verge Rev | Tested end to end (installer, guardian, service, deep-profile). |
| macOS | Verge data dir / log paths and `ps`-based detection are implemented but **untested**. Run the guardian at login with a launchd agent running `python3 -I ~/.local/bin/agy-guardian run`. |
| Windows | The guardian works with a TCP controller (`--controller http://127.0.0.1:9097`); there is no service installer — register `python agy-guardian run` with Task Scheduler (At log on). Process-path detection needs `ps` and is skipped; rely on `PROCESS-NAME` + domain rules. |

## Verify

1. `agy-guardian status` lists your nodes; `now` / `pinned` is a healthy node.
2. `curl --unix-socket <controller> http://localhost/connections` (or the client's UI) shows Antigravity's
   `language_server` connections ending in `… > Antigravity > <node>`.
3. Failover drill: `agy-guardian run --once --dry-run -v --inject-fail <current-node>` prints a different target.
4. Run a multi-minute agent task, then `grep -cE "stream reading error|run.go:308" ~/.config/Antigravity/logs/language_server.log`
   should not grow (compare with the count before).

## Uninstall

```bash
python3 modules/network/agy-net-guardian/install.py --uninstall --apply          # add --purge to delete config/state
```

Removes the managed block, the hot-applied lines, the service and the binary (backups are kept next to each file).

## Tests (offline, no real proxy touched)

```bash
python3 -m unittest discover -s modules/network/agy-net-guardian/tests -v
```

36+ tests: a fake mihomo controller drives the guardian logic; the installer runs end to end against an isolated
mihomo with fake nodes and a fake subscription URL, with `systemctl` shimmed so no test can touch your real service.

## Privacy

The module never reads, prints, copies or stores subscription URLs or node credentials. Node names appear only in
your local state and logs. Before publishing anything derived from this setup run
[`tools/check-no-secrets.py`](../../../tools/check-no-secrets.py).
