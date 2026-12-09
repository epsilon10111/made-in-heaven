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
| **Proxy group `Antigravity`** (mihomo `select`, `include-all`) | Contains *every* node of whatever subscription is active, minus info pseudo-nodes ("traffic left", "expires"). Switching subscriptions needs no edits. |
| **Routing rules** (prepended) | Antigravity processes and the three managed Google endpoints use the selector. For TCP/443 to the OAuth hosts listed below, the processes follow the client’s existing routing rules. The language server uses TCP for the managed Google endpoints. |
| **`agy-guardian`** (single Python file, stdlib only) | Probes the auth and inference endpoints and reads `language_server.log`. Switching the group moves new connections to the selected exit. Open connections can finish on the old exit. The selector retains its selection on exit. |
| **`deep-profile`** | Starts a throw-away mihomo, holds an idle TLS connection to Google through each node (cap 165 s) and records which nodes cut idle streams. Nodes that survive are preferred forever (until the subscription changes). |
| **systemd user service** (Linux) | Starts at login, restarts on crash. The selector keeps its last choice if the daemon stops. A fresh selector defaults to REJECT. |

## Prerequisites

- A **mihomo-based client with its external controller enabled** (Clash Verge Rev is automated; Clash Party / FlClash /
  bare mihomo work with `--controller http://127.0.0.1:PORT --secret …` but you paste the printed block yourself).
- Python ≥ 3.8. `deep-profile` and upgrades of regenerated Verge configurations need PyYAML (`python3 -m pip install --user pyyaml`).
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
agy-guardian release                     # select REJECT; the running guardian can reassess
agy-guardian resume                      # only needed with "region_pause": true: clear the pause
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
| `region_penalty_seconds` | 21600 | how long an exit that Google refused for its region is shunned |
| `region_pause` | `false` | `true` = also route all new connections to `REJECT` after any region rejection, until `agy-guardian resume` |

## How Selection Works (so you can predict it)

1. The current exit gets two consecutive failed probe rounds before a probe-triggered switch. One successful round resets the count. A backup must pass both endpoints in its two most recent rounds, or its first round at startup.
2. Nodes with a recent log-reported failure are **penalised** (90 s, doubling per strike in 24 h, cap 6 h).
3. Tier **−1** has a verified generation and an idle hold of at least 140 s in the last 24 hours. A later strike, region rejection or failed idle measurement invalidates the preference. The remaining tiers use idle survival (0 for ≥ 140 s, 1 for unknown or borderline, 2 for < 120 s), with a penalty of three tiers for recent strikes. Ties use your `order`, then latency.
4. It **stays** on a healthy current node, and only moves to a better tier after that node has a full run of good probes
   (no flapping). A confirmed application error can trigger an immediate switch.
5. When every endpoint fails in a round across multiple nodes, new connections go to `REJECT`. The guardian preserves existing connections and node histories. New connections can use an eligible exit after connectivity recovers.
6. A generation error containing `User location is not supported` means Google refused **that exit's region**. The guardian shuns the exit for 6 hours (`region_penalty_seconds`, persisted across restarts), closes only the stuck inference HTTP/2 connections (`daily-cloudcode-pa.googleapis.com` / `cloudcode-pa.googleapis.com`) pinned to that shunned exit so retries move immediately instead of reusing the refused connection, and fails over to the next eligible exit; it never stops traffic for the other exits or touches non-inference connections. If the failing exit cannot be identified (mixed routes), any lingering inference connection on an already-shunned exit is cleared without penalising the current exit. Set `"region_pause": true` to opt in to the old behaviour: also route every new connection to `REJECT` until `agy-guardian resume`. Background configuration 403s (`fetch_config … Detected location: CN`) do not trigger either.
7. Transport failures penalise only an unambiguous exit. All fallback selections use the guardian's cooldown list. When every candidate is cooling down or unhealthy, the selector goes to `REJECT` and existing streams can finish. A client can continue using an already established connection.

With `region_pause` enabled, HTTPS to exact hosts `accounts.google.com`, `oauth2.googleapis.com`, `openidconnect.googleapis.com` and `www.googleapis.com` still follows the ordinary proxy rules. This covers token refresh and user info. Mihomo matches the host and port. Startup calls such as `loadCodeAssist` on the same host as `streamGenerateContent` remain blocked. Check that a signed-in window reaches the workspace before declaring startup restored.

**Google decides by exit IP, not by node name.** Observed: the same Hysteria2 nodes on AWS native IPs were accepted far more often than relay/data-centre exits that Google geolocates to a refused country (`Detected location: CN`). The guardian cannot see Google's verdict ahead of time; it learns from refusals. Put exits you trust first with `order`, and expect an exit that was fine yesterday to be refused today.


### Verify generation on one exit

`agy-guardian deep-profile --verify-generation "<node>"` starts a temporary local mihomo with a listener for that exit. After the idle test passes, it uses your signed-in `agy` CLI for one real model turn in a temporary workspace. This consumes one request when you run it. The verifier requires the exact requested reply and an inference connection in the isolated core log. A successful check stores a private timestamp for that exit. Tier −1 appears in `agy-guardian status` on the next cycle. Ordinary health checks and request-start log lines cannot earn this tier.

## Known Limit: Clash Verge 2.5.2 Does Not Expand `prepend-*` in the Global Merge.yaml

The installer writes its group and rules as a managed block (`prepend-proxy-groups` / `prepend-rules`) in the global `Merge.yaml` and hot-applies them to the running core. On Clash Verge **2.5.2** the keys in that block are left as inert top-level keys when the config is regenerated (boot, subscription refresh), so the group is **gone after the next regeneration** and the guardian logs `group 'Antigravity' not found - waiting`. Check with `curl --unix-socket /tmp/verge/verge-mihomo.sock http://localhost/proxies/Antigravity`.

Until the installer does this itself, apply the same group and rules from the profile **Script** (`profiles/Script.js`), which Verge does run on every regeneration. Append before `return config;`, replacing any existing group of the same name so its type is always `select` (a `fallback` group silently picks the first alive node and the guardian refuses to run on it):

```js
const agy = { name: "Antigravity", type: "select", proxies: ["REJECT"], "include-all": true,
  "exclude-filter": "(?i)(剩余流量|套餐到期|到期|流量|官网|订阅|expire|traffic|remaining|official|website)" };
const i = config["proxy-groups"].findIndex((g) => g && g.name === agy.name);
if (i >= 0) config["proxy-groups"][i] = agy; else config["proxy-groups"].push(agy);
const agyRules = [ /* the rules the installer prints: QUIC REJECT, process path, language_server, three Google hosts */ ];
config.rules = [...agyRules, ...config.rules.filter((r) => !agyRules.includes(r))];
```

Validate with `mihomo -t` before relying on it, and keep the group defined in one place only.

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

1. `agy-guardian status` lists your nodes; `now` names the selected exit or `REJECT` while new connections are paused.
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
