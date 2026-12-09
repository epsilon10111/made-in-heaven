# Network Debugging Playbook for Antigravity (Agent Edition)

> **Audience**: an AI coding agent asked to make Antigravity stable behind a proxy / VPN.
> **Method in one line**: *measure the real path with the real endpoints, classify the failure, fix the narrowest thing, verify under real load, keep a rollback.*
> Everything below was learned debugging a real setup (Linux, Clash Verge Rev / mihomo 1.19, TUN mode, a commercial multi-protocol subscription). Observations are **evidence, not universal truth** — re-measure on the user's machine.

---

## 0. Hard Rules (read before touching anything)

1. **Secrets never leave the machine.** Subscription URLs, node servers, UUIDs, passwords, tokens and the user's username/paths are private.
   - Do not print, paste, commit, summarise-with-values, or send them to any external service (including web searches and web fetches).
   - When you must read `profiles.yaml` / the generated config, extract only the fields you need (`current`, `file`, `merge`), never `url:`; never `cat` a profile file.
   - Reports use node names only when the user needs to choose one; otherwise say "node A/B".
   - Before any commit/push of work derived from this setup: `python3 tools/check-no-secrets.py` (add `--history` if commits exist). It must say `clean`.
2. **Consent before change.** Diagnosis is read-only. Show a plan (`install.py` without `--apply` prints one) and wait for a yes before editing proxy config, installing a service, or reloading the proxy core.
3. **Back up, validate, then apply, and be able to undo.** Every edited file gets a timestamped copy; configs are validated (`mihomo -t`) before the live reload; a failed reload restores the original.
4. **Never test against the user's live setup.** Use an isolated instance (a throw-away mihomo with its own temp dir/ports, fake data, a fake `systemctl` on `PATH`). *Incident:* an installer test once ran `systemctl --user disable --now` and deleted the user's real service because the test's `--no-service` flag was ignored by the uninstall path. The user was unprotected for ~2 minutes. Tests now carry a tripwire that fails if the real unit file changes.
5. **Preserve the user's Antigravity and proxy sessions.** A failover changes the group's destination for new connections and lets existing streams finish.
6. **Scope everything to Antigravity.** One dedicated group, rules matching Antigravity processes/domains only. Do not change the user's global node selection, DNS, TUN or other apps' routes.

---

## 1. Symptom → Evidence Map

Logs: Linux `~/.config/Antigravity/logs/` · macOS `~/Library/Application Support/Antigravity/logs/` · Windows `%APPDATA%\Antigravity\logs\` (`language_server.log`, `main.log`).

| What the user sees | What the log says | Meaning |
| :--- | :--- | :--- |
| Agent step fails: **`Agent execution terminated due to error`** (with an Error ID), then retries | `run.go: Run: attempt N failed (stream reading error: unexpected EOF), retrying in Xs` and/or `Post ".../v1internal:streamGenerateContent?alt=sse": EOF` | The **streaming** connection was cut mid-flight. Network path problem (this playbook). |
| App opens, then **closes by itself in ~10 s** | `Get "https://www.googleapis.com/oauth2/v2/userinfo": EOF` / `tokeninfo … EOF`, then `Got signal terminated` | The **auth** endpoint is unreachable through the current node (inference may still work). |
| Every message fails within ~2 s, nothing streams | `agent executor error: … transport error (InvalidArgument, HTTP 400): User location is not supported for the API use.` (`FAILED_PRECONDITION`) | Google answered the generation request with a region rejection of **that exit**. The guardian shuns the exit for 6 hours, drops stuck inference HTTP/2 connections pinned to that shunned exit so retries do not keep hitting it, and fails over to the next eligible one. If every exit keeps being refused, the cause is not one node: check the exit IPs' geolocation (relay/data-centre ranges are refused more often than native ones) and the account's ToS country. |
| Constant 403s in the log, app otherwise works | `PERMISSION_DENIED (code 403): Your location is not eligible … Detected location: CN` from `aicode.googleapis.com` (`fetchConfig`, `fetchLicenses`) | **Red herring for node choice.** Observed identical through exits in several countries; it is account/service-side and the app falls back to another config path. Only act on it if `streamGenerateContent` itself returns 403. |
| Slow first token, occasional timeouts | `context deadline exceeded`, long gaps between `http_helpers.go: URL:` lines | Latency / packet loss; compare nodes with step 4. |

---

## 2. The Workflow

### Step 1 — Identify the proxy stack (read-only)

- Which client? (`ps` for `mihomo` / `clash` / `sing-box` / `v2ray`; common GUIs: Clash Verge Rev, Clash Party, FlClash.) Is there an **external controller** (unix socket or `127.0.0.1:9090/9097`)? Secret needed?
- How does traffic enter the proxy? **TUN** (a `Mihomo`/`utun` interface exists), **system proxy**, or **env vars** (`HTTPS_PROXY`). Check `ip -br addr`, system proxy settings, `env | grep -i proxy`.
- Only mihomo-based clients are automated by `agy-net-guardian`. For anything else, the method (steps 2–6) still applies; apply the fix by hand in that client.

### Step 2 — Quantify the failure (read-only)

```bash
LOG=~/.config/Antigravity/logs/language_server.log
grep -c "stream reading error" "$LOG"; grep -c "userinfo.*EOF\|tokeninfo.*EOF" "$LOG"
grep "run.go:308" "$LOG" | tail -20
```

Compute **time from request start (`streamGenerateContent` line) to the EOF** per failed attempt, and look at the distribution:

- **Clustered around a constant** (e.g. many failures at 37–60 s, or ~110 s) ⇒ something on the path cuts *idle/long* streams at a fixed timer (CDN/WebSocket front-end, NAT, node timeout). Node-quality-independent: probing `generate_204` will look fine.
- **Random** ⇒ flaky node or loss; fix by health-gated failover.
- If only `userinfo` or `tokeninfo` fails, inspect the ordinary HTTPS route for `www.googleapis.com`. If OAuth answers but a paused client still cannot open a workspace, check `loadCodeAssist` on the shared inference host. Keep the region pause in effect during this check.

### Step 3 — Find out how Antigravity's traffic is actually routed (don't assume)

Antigravity's `language_server` is a Go binary that does **not** follow GUI system-proxy settings; it works only if TUN captures it, or env proxy vars / app settings are set. Ask the proxy core what it sees:

```bash
# mihomo: which process → which rule → which chain
curl -s --unix-socket /tmp/verge/verge-mihomo.sock http://localhost/connections | python3 -c "
import sys,json
for c in json.load(sys.stdin)['connections']:
    m=c['metadata']
    if 'antigravity' in (m.get('processPath') or '').lower():
        print(m.get('host'), '|', c['rule'], c['rulePayload'][:40], '|', ' > '.join(reversed(c['chains'])))"
```

If no Antigravity connection appears, traffic is bypassing the proxy (or going DIRECT): fix routing first (TUN on, or per-process rule) — nothing else matters until it shows up here.

### Step 4 — Test every candidate path with the REAL endpoints

`https://www.gstatic.com/generate_204` answering says nothing about Google API reachability. Probe **both** of these, per node, several rounds:

| Path | URL | Failure it reveals |
| :--- | :--- | :--- |
| auth | `https://www.googleapis.com/oauth2/v3/tokeninfo` | node blocks/mangles `googleapis.com` ⇒ app exits at startup |
| inference | `https://daily-cloudcode-pa.googleapis.com/` | node can't carry the agent stream |

mihomo gives this without any config change: `GET /proxies/<node>/delay?url=<URL>&timeout=4000`. `agy-guardian profile` prints the whole table. A node is usable only if **both** answer, repeatedly.

### Step 5 — Test idle survival (the discriminator for streaming)

A node can pass step 4 and still cut a stream that sits idle (the model "thinking", tool running). Test it in isolation, never through the live proxy selection:

```bash
agy-guardian deep-profile        # isolated mihomo, one local listener per node, idle TLS hold up to 165 s
```

Interpretation (from one real subscription — re-measure!):

| Node family (observed) | Auth | Inference | Idle hold |
| :--- | :--- | :--- | :--- |
| Hysteria2 (QUIC/UDP) | ok | ok | survived the 165 s cap |
| VMess + WebSocket via CDN front host | ok | ok | **cut at ~60 s** (some also EOF at handshake) |
| AnyTLS (several exits) | varies **by exit**: some exits block the auth endpoint completely (always EOF); others pass | ok | varies by exit: some cut at ~37–55 s, others survive to Google's own ~154 s |
| "Info" pseudo-nodes (traffic left / expiry) | n/a | n/a | exclude by name pattern |

Google's own front-ends close idle connections around 150 s, so "closed at ≈154 s" counts as a pass; "closed ≪ 120 s" is the node/route.

### Step 5b — Reproduce without the user: one-shot requests through each candidate

For a specific candidate, run `agy-guardian deep-profile --verify-generation "<node>"` with the user's approval for one real model turn. It first measures idle survival in an isolated mihomo instance, then checks the CLI reply and the inference route. Only a completed verification gives the exit priority for the next 24 hours. Keep the live group on its existing selection throughout the check.

### Step 6 — Classify and choose the narrowest fix

| Finding | Fix |
| :--- | :--- |
| Idle cut at a fixed timer on some node families | Exclude/deprioritise them for Antigravity only (tiering by measured idle survival). |
| One hostname blocked on some nodes | Health gate = auth **and** inference; never gstatic. |
| Nodes flap over minutes | Fast failover + penalties with back-off + keep-alive on the current healthy node (don't flap back and forth). |
| Antigravity not in the proxy at all | Add a per-process/per-domain rule (or enable TUN); this is routing, not node quality. |
| Everything dead on every node | Not a node problem: DNS, TUN loop, local firewall, expired subscription. Stop and report. |

The packaged fix for the common cases is the module [`agy-net-guardian`](../modules/network/agy-net-guardian/GUIDE.md): a dedicated `Antigravity` group over all subscription nodes + a guardian that probes, learns from the log and fails over.

### Step 7 — Apply (with consent)

```bash
python3 modules/network/agy-net-guardian/install.py            # plan: read-only, show it to the user
python3 modules/network/agy-net-guardian/install.py --apply    # after a yes
agy-guardian deep-profile && agy-guardian status
```

Handle the exits: `2` = conflict (existing `prepend-rules`/`prepend-proxy-groups` in the merge file, or a group with that name) → merge by hand / `--group other`; `3` = no controller → ask the user to enable it; `4` = apply failed and was rolled back → report the message.

### Step 8 — Verify under real load (a quiet app proves nothing)

1. `agy-guardian status` — healthy node pinned, tiers sensible.
2. Step 3 command — Antigravity's connections end in `Antigravity > <node>`.
3. **Failover drill** (no live impact): `agy-guardian run --once --dry-run -v --inject-fail <current-node>` → a different target.
4. Ask the user to run a **multi-minute agent task**; count `stream reading error` before/after. Zero growth over a long task is the success criterion; an idle app producing zero errors is *not* evidence.
5. Confirm unrelated traffic (browser, other apps) still uses its old routes.

### Step 9 — Hand over

Tell the user: what was changed (files + backups), how to see status, how to roll back (`install.py --uninstall --apply`), what is *not* fixed (e.g. the `Detected location: CN` 403 lines, or a mid-stream drop when a node truly dies — the retry now lands on a good node within seconds instead of 20–40 s), and what you could not verify.

---

## 3. When the User Changes Subscription / Provider

Design rule: **nothing node-specific is stored in this repository or in the proxy config.**

- The group uses mihomo `include-all`, so it adopts the new subscription's nodes automatically; info pseudo-nodes are dropped by a name regex (tune `ignore_nodes_regex` / the group's `exclude-filter` if the new provider names them differently).
- The block lives in the **global** `Merge.yaml`, which survives subscription switches (a per-profile merge would not).
- After switching: `agy-guardian status` (nodes listed?) → `agy-guardian deep-profile` (stale entries are pruned) → done. If the new provider only exposes `proxy-providers`, selection still works from probes and log feedback, but idle-survival can't be pre-measured.
- If a provider's nodes are all CDN-fronted/WebSocket types, expect step 5 to show the ~60 s cut on everything; then the real fix is a different provider or a self-hosted exit — say so rather than papering over it.

## 4. Other Clients

| Client | What transfers |
| :--- | :--- |
| Clash Verge Rev | Fully automated (installer, merge block, hot-apply). |
| Clash Party / FlClash / bare mihomo | The guardian works through the controller (`--controller http://127.0.0.1:PORT --secret …`). Create the group + rules from the block `install.py` prints (rename `prepend-*` keys to `proxy-groups` / `rules`, or use the client's override syntax). |
| sing-box / v2rayN / Surge / Shadowrocket | No controller compatibility. Reuse the *method*: step 4–5 measurements, then configure an Antigravity-only outbound with health-gated failover in that client's own terms. |

## 5. Anti-Patterns (each one cost real time)

- **Health-checking with `generate_204`.** Passes on nodes that block `googleapis.com` or cut streams.
- **A static "best node" list.** Nodes flap; the fixed first choice will be the one that is down.
- **Closing open connections on normal failover.** This interrupts work that could still finish on the old exit. Let healthy/draining streams finish and skip log attribution while multiple exits could have produced an error. Only close inference HTTP/2 connections pinned to an exit that Google already explicitly refused with HTTP 400 (`User location is not supported`), where no stream can succeed and leaving the connection pooled causes minutes of repeated 400s.
- **Switching on every probe wobble.** Stay on a healthy node; promote only after a full run of good probes.
- **Chasing the `CN` 403.** Same under every exit; it is not why streams die.
- **Treating "no errors for 20 minutes" as success** when the agent was idle.
- **Editing the generated runtime config as the source of truth.** The client regenerates it. Persist in the merge file; hot-apply to the runtime only for immediacy.
- **Testing against live services/config.** See rule 4.
- **Letting the proxy select an exit independently.** The managed group uses a selector whose first choice is `REJECT`. Only the guardian performs automatic failover, after checking cooldowns and health.
- **Penalising every node during a local outage.** When every node fails, pause new connections, retain node histories and check Wi-Fi or uplink events. Restore routing when an eligible exit is healthy.
- **Switching exits on a generation region rejection without remembering it.** Shun the refused exit for hours (persist it across restarts) and move to another; do not hand traffic back to the same exit after 90 seconds. Pausing every exit on one rejection (`region_pause`) turns a per-exit problem into a total outage, so keep it opt-in. Keep background configuration 403s separate.
- **Defining the managed group as `fallback`.** A fallback group silently picks the first alive member, which may be an exit the service refuses, and the guardian then refuses to run on a non-selector group. The group must be a `select` whose first choice is `REJECT`.
- **Assuming the client expands `prepend-*` in the global Merge.yaml.** Clash Verge 2.5.2 leaves them as inert top-level keys. Apply the group and rules from the profile Script (`profiles/Script.js`) so they survive every regeneration.

## 6. Report Template (copy for the user)

```text
Diagnosis:  <signature + counts + timing pattern>            (e.g. 41× stream EOF, clustered at 40–115 s)
Path:       <how Antigravity is routed; proxied? via which group/node>
Findings:   <per node family: auth / inference / idle-survival>   (no credentials, no URLs)
Change:     <files edited + backup paths; service installed>
Verify:     <failover drill result; long-task error count before/after>
Rollback:   python3 modules/network/agy-net-guardian/install.py --uninstall --apply
Not fixed / unverified: <...>
```
