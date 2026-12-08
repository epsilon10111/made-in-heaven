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
| **`agy-guardian`** (single Python file, stdlib only) | Probes the auth and inference endpoints and reads `language_server.log`. Switching the group moves new connections to the selected exit. Open connections can finish on the old exit. Releases its pin on exit. |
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
| `process_match` | `["antigravity"]` | process path substrings used to observe Antigravity connections |
| `ignore_nodes_regex` | info-node words | pseudo-nodes excluded from probing and selection |
| `penalty_seconds` / `penalty_max_seconds` | 90 / 21600 | exponential back-off for repeat offenders |

## How Selection Works (so you can predict it)

1. The current exit gets two consecutive failed probe rounds before a probe-triggered switch. One successful round resets the count. A backup must pass both endpoints in its two most recent rounds, or its first round at startup.
2. Nodes with a recent log-reported failure are **penalised** (90 s, doubling per strike in 24 h, cap 6 h).
3. Tier **−1** has a verified generation and an idle hold of at least 140 s in the last 24 hours. A later strike, region rejection or failed idle measurement invalidates the preference. The remaining tiers use idle survival (0 for ≥ 140 s, 1 for unknown or borderline, 2 for < 120 s), with a penalty of three tiers for recent strikes. Ties use your `order`, then latency.
4. It **stays** on a healthy current node, and only moves to a better tier after that node has a full run of good probes
   (no flapping). A confirmed application error can trigger an immediate switch.
5. **A round where every node fails is a local network outage** (Wi-Fi roam, DHCP restart, uplink loss), not N dead
   nodes. The guardian then **holds the current pin**: no penalties, no connection kills, those failures are not
   written to node history, and log EOFs are ignored for 90 s. It never releases the pin just because nothing looks
   healthy — handing Antigravity back to the client's global selection would put it on a node that was never vetted
   (and some exits are rejected by Google for generation with `HTTP 400 … User location is not supported`).
6. **Region rejections count against the node**: a `User location is not supported` line in the log penalises the node
   in use and fails over immediately — even during an outage, because Google answered. The `fetch_config … Detected
   location: CN` 403 lines are a different, harmless message and are not treated as a signal.
7. Old streams and HTTP/2 connections can outlive a switch. When connection observations span multiple possible exits, the guardian skips that batch of log errors. A region cooldown excludes the exit even when all other candidates are penalised. If no eligible backup exists, the guardian holds its selection.

### Verify generation on one exit

`agy-guardian deep-profile --verify-generation "<node>"` starts a temporary local mihomo with a listener for that exit. After the idle test passes, it uses your signed-in `agy` CLI for one real model turn in a temporary workspace. This consumes one request when you run it. The verifier requires the exact requested reply and an inference connection in the isolated core log. A successful check stores a private timestamp for that exit. Tier −1 appears in `agy-guardian status` on the next cycle. Ordinary health checks and request-start log lines cannot earn this tier.

## Migrating From a Hand-Built Setup

If you (or an agent) already created an `Antigravity` group by hand — e.g. inside a Clash Verge **Script** — the
installer stops with `CONFLICT` (exit 2) instead of overwriting it. Migrate once, then keep the script neutral:

1. Snapshot both the generated config and the script (`cp -p … ….pre-migration-<timestamp>`).
2. Remove your hand-built group and its rules from the script (or from the generated config), keeping everything else.
3. Validate (`mihomo -t -d <data-dir> -f <config>`) and reload; roll back from the snapshot if validation or reload fails.
4. `python3 modules/network/agy-net-guardian/install.py --apply` — it writes the managed block to the **global**
   `Merge.yaml`, hot-applies it and replaces any older `agy-guardian` binary and service.
5. Leave a comment in the script saying the group is managed by the module. **Never define the group in two places**:
   a duplicate name makes the generated config invalid and the client may fall back to an old profile.

Optionally pin your preferred exits locally (never committed): add `"order": ["<node>", …]` to the guardian's
`config.json`. Measured idle-survival still outranks `order`; `order` only breaks ties between equally good nodes.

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
