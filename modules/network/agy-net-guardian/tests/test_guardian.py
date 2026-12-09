"""Offline tests for agy-guardian. A fake mihomo controller (HTTP over a unix socket) stands in for the
real proxy client, so nothing here touches a real network or a real proxy configuration.

Run:  python3 -m unittest discover -s modules/network/agy-net-guardian/tests -v
"""
import argparse
import http.server
import importlib.machinery
import importlib.util
import json
import os
import shutil
import socket
import socketserver
import tempfile
import threading
import time
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(HERE, "..", "bin", "agy-guardian")


def load_module():
    loader = importlib.machinery.SourceFileLoader("agy_guardian", BIN)
    spec = importlib.util.spec_from_loader("agy_guardian", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


class FakeMihomo:
    GROUP = "Antigravity"

    def __init__(self, sock_path):
        self.nodes = {"A": 50, "B": 30, "C": 100}            # name -> latency (ms)
        self.down = set()                                    # nodes that time out
        self.auth_blocked = set()                            # nodes that answer inference but not auth
        self.now = "A"
        self.conns = []
        self.deleted_conns, self.puts, self.deletes = [], [], []
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, code, obj=None):
                body = json.dumps(obj if obj is not None else {}).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                u = urllib.parse.urlparse(self.path)
                path, qs = urllib.parse.unquote(u.path), urllib.parse.parse_qs(u.query)
                if path == "/version":
                    return self._send(200, {"version": "fake"})
                if path == "/proxies":
                    return self._send(200, {"proxies": outer.proxies()})
                if path == "/connections":
                    return self._send(200, {"connections": outer.conns})
                if path == "/proxies/" + outer.GROUP:
                    return self._send(200, outer.proxies()[outer.GROUP])
                if path.startswith("/proxies/") and path.endswith("/delay"):
                    name = path[len("/proxies/"):-len("/delay")]
                    url = qs.get("url", [""])[0]
                    if name in outer.down or (name in outer.auth_blocked and "tokeninfo" in url) or name not in outer.nodes:
                        return self._send(504, {"message": "Timeout"})
                    return self._send(200, {"delay": outer.nodes[name]})
                self._send(404)

            def do_PUT(self):
                n = int(self.headers.get("Content-Length", 0))
                body = json.loads(self.rfile.read(n) or b"{}")
                if self.path.endswith("/" + outer.GROUP):
                    outer.now = body["name"]
                    outer.puts.append(body["name"])
                    return self._send(204)
                self._send(404)

            def do_DELETE(self):
                if self.path.startswith("/connections/"):
                    cid = self.path.rsplit("/", 1)[1]
                    outer.deleted_conns.append(cid)
                    outer.conns = [c for c in outer.conns if c["id"] != cid]
                    return self._send(204)
                if self.path.endswith("/" + outer.GROUP):
                    outer.now = "REJECT"
                    outer.deletes.append(1)
                    return self._send(204)
                self._send(404)

        class Srv(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
            daemon_threads = True

        self.srv = Srv(sock_path, H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def proxies(self):
        p = {n: {"type": "Hysteria2"} for n in self.nodes}
        p["剩余流量：1GB"] = {"type": "Hysteria2"}            # airport info pseudo-node
        p["DIRECT"] = {"type": "Direct"}
        p["MainSelector"] = {"type": "Selector", "all": list(self.nodes)}
        p["REJECT"] = {"type": "Reject"}
        p[self.GROUP] = {"type": "Selector", "now": self.now,
                         "all": ["REJECT"] + list(self.nodes) + ["剩余流量：1GB", "DIRECT", "MainSelector"]}
        return p

    def conn(self, cid, node, path="/home/u/.local/opt/antigravity/resources/bin/language_server"):
        self.conns.append({"id": cid, "metadata": {"processPath": path}, "chains": [node, self.GROUP]})

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


class GuardianTests(unittest.TestCase):
    def setUp(self):
        self.mod = load_module()
        self.dir = tempfile.mkdtemp(prefix="agy-test-")
        self.t = [time.time()]
        self.mod.clock = lambda: self.t[0]
        self.fake = FakeMihomo(os.path.join(self.dir, "ctl.sock"))
        self.log_path = os.path.join(self.dir, "language_server.log")
        open(self.log_path, "w").close()
        self.cfg = dict(self.mod.DEFAULTS, language_server_log=self.log_path)
        self.api = self.mod.Client("unix:" + os.path.join(self.dir, "ctl.sock"))
        self.state = self.mod.State(os.path.join(self.dir, "state.json"))
        self.g = self.mod.Guardian(self.api, self.cfg, self.state)

    def tearDown(self):
        self.fake.close()
        shutil.rmtree(self.dir, ignore_errors=True)

    def append_log(self, line):
        with open(self.log_path, "a") as f:
            f.write(line + "\n")

    # ---- discovery
    def test_members_exclude_groups_direct_and_info_nodes(self):
        g, members, err = self.g.members()
        self.assertEqual([n for n, _ in members], ["A", "B", "C"])
        self.assertEqual(err, "")

    def test_missing_group_is_reported_not_crashed(self):
        self.cfg["group"] = "Nope"
        g, members, err = self.mod.Guardian(self.api, self.cfg, self.state).members()
        self.assertIsNone(g)
        self.assertIn("not found", err)

    # ---- selection
    def test_first_cycle_pins_the_healthy_current_node(self):
        self.g.cycle()
        self.assertEqual(self.fake.now, "A")           # stability: keep the client's healthy choice

    def test_two_consecutive_failures_switch_new_connections_and_preserve_open_streams(self):
        self.g.cycle()
        self.fake.conn("agy-on-A", "A")
        self.fake.conn("other-on-A", "A", path="/usr/bin/curl")
        self.fake.conn("agy-on-C", "C")
        self.fake.down.add("A")
        self.g.cycle()
        self.assertEqual(self.fake.now, "A")
        self.fake.down.clear()
        self.g.cycle()
        self.fake.down.add("A")
        self.g.cycle()
        self.assertEqual(self.fake.now, "A")
        self.g.cycle()
        self.assertEqual(self.fake.now, "B")           # B is faster than C
        self.assertEqual(self.fake.deleted_conns, [])
        self.assertEqual(len(self.fake.conns), 3)

    def test_auth_blocked_node_is_unhealthy_even_if_inference_answers(self):
        self.fake.auth_blocked.add("A")
        self.g.cycle()
        self.g.cycle()
        self.assertNotEqual(self.fake.now, "A")
        self.assertIn(self.fake.now, ("B", "C"))

    def test_total_failure_blocks_new_connections_and_preserves_old_streams(self):
        self.g.cycle()
        self.assertEqual(self.fake.now, "A")
        self.fake.conn("agy-on-A", "A")
        self.fake.down.update(self.fake.nodes)
        self.g.cycle()
        self.assertEqual(self.fake.now, "REJECT")
        self.assertEqual(self.fake.deletes, [])
        self.assertEqual(self.fake.deleted_conns, [])     # and no connection is killed mid-outage
        self.assertGreater(self.g.outage_until, self.t[0])

    def test_outage_makes_log_eofs_blameless_but_not_region_rejections(self):
        self.g.cycle()
        self.g.tail.new_lines()
        self.fake.down.update(self.fake.nodes)
        self.g.cycle()                                     # outage detected
        self.append_log('W1202 14:00:00.000000 1 x.go:1] Get "https://www.googleapis.com/oauth2/v2/userinfo": EOF')
        self.assertFalse(self.g.check_log("A"))
        self.assertEqual(self.state.recent_strikes("A", self.t[0]), [])
        self.append_log('E1202 14:00:01.000000 1 errorreport.go:282] agent executor error: generating and executing: transport error (InvalidArgument, HTTP 400): User location is not supported for the API use.')
        self.assertTrue(self.g.check_log("A"))             # a 400 means Google answered: that IS about this exit
        self.assertIn("A", self.state.region)              # so the exit is shunned for hours ...
        self.assertFalse(self.state.region_stop.exists())  # ... without stopping every other exit

    def test_outage_ends_and_normal_failover_resumes(self):
        self.g.cycle()
        self.fake.down.update(self.fake.nodes)
        self.g.cycle()
        self.fake.down.clear()
        self.fake.down.add("A")                            # A is really bad, others recovered
        self.t[0] += 120                                   # outage grace has passed
        self.g.cycle()
        self.assertIn(self.fake.now, ("B", "C"))
        self.g.cycle()
        self.assertIn(self.fake.now, ("B", "C"))

    def test_partial_failure_is_not_an_outage(self):
        self.g.cycle()
        self.fake.down.update({"A", "B"})
        self.g.cycle()
        self.g.cycle()
        self.assertEqual(self.fake.now, "C")
        self.assertEqual(self.g.outage_until, 0.0)

    def test_single_node_group_is_never_called_an_outage(self):
        self.fake.nodes = {"A": 50}
        self.fake.down.add("A")
        self.g.cycle()
        self.assertEqual(self.g.outage_until, 0.0)

    def test_region_rejection_fails_over_to_another_exit_and_never_stops_traffic(self):
        self.g.cycle()
        self.g.tail.new_lines()
        self.fake.conn("agy-on-A", "A")
        self.append_log('E1202 18:00:35.432941 1 errorreport.go:282] agent executor error: generating and executing: transport error (InvalidArgument, HTTP 400): User location is not supported for the API use.: FAILED_PRECONDITION (code 400): User location is not supported for the API use.')
        self.assertTrue(self.g.check_log("A"))
        self.g.cycle(probe=False)
        self.assertIn(self.fake.now, ("B", "C"))           # moved to a different exit, never REJECT
        self.assertNotIn("REJECT", self.fake.puts)
        self.assertEqual(self.fake.deleted_conns, [])
        self.assertFalse(self.state.region_stop.exists())
        self.t[0] += 86401                                  # a restart much later still honours the 6 h shunning window
        restarted = self.mod.Guardian(self.api, self.cfg, self.mod.State(self.state.path))
        restarted.cycle()
        self.assertNotEqual(self.fake.now, "REJECT")

    def test_opt_in_region_pause_still_works_and_resume_clears_it(self):
        self.cfg["region_pause"] = True
        g = self.mod.Guardian(self.api, self.cfg, self.state)
        g.cycle()
        g.tail.new_lines()
        self.append_log('E1202 18:00:35.432941 1 errorreport.go:282] agent executor error: transport error (InvalidArgument, HTTP 400): User location is not supported for the API use.')
        self.assertTrue(g.check_log("A"))
        g.cycle(probe=False)
        self.assertEqual(self.fake.now, "REJECT")
        self.assertTrue(self.state.region_stop.exists())
        with mock.patch.object(self.mod.sys, "argv", ["agy-guardian", "resume"]), mock.patch.object(
            self.mod, "app_dirs", return_value=(self.dir, self.dir)
        ), mock.patch.object(self.mod, "detect_controller", return_value=(self.api, "ok")):
            self.mod.main()
        g.cycle()
        self.assertIn(self.fake.now, self.fake.nodes)

    def test_stale_latch_from_an_older_version_is_cleared_and_never_blocks(self):
        self.state.region_stop.parent.mkdir(parents=True, exist_ok=True)
        self.state.region_stop.touch()
        g = self.mod.Guardian(self.api, self.cfg, self.state)   # region_pause is off by default
        self.assertFalse(self.state.region_stop.exists())
        g.cycle()
        self.assertIn(self.fake.now, self.fake.nodes)

    def test_region_rejection_drops_only_shunned_inference_connections(self):
        self.g.cycle()
        self.g.tail.new_lines()
        self.fake.conn("inf-A", "A")
        self.fake.conns[-1]["metadata"]["host"] = "daily-cloudcode-pa.googleapis.com"
        self.fake.conn("auth-A", "A")
        self.fake.conns[-1]["metadata"]["host"] = "www.googleapis.com"
        self.fake.conn("aicode-A", "A")
        self.fake.conns[-1]["metadata"]["host"] = "aicode.googleapis.com"
        self.fake.conn("play-A", "A")
        self.fake.conns[-1]["metadata"]["host"] = "play.googleapis.com"
        self.append_log("agent executor error: HTTP 400 User location is not supported")
        self.assertTrue(self.g.check_log("A"))
        self.assertIn("A", self.state.region)
        self.assertEqual(self.fake.deleted_conns, ["inf-A"])   # only the stuck inference HTTP/2 connection is dropped
        self.g.cycle(probe=False)
        self.assertIn(self.fake.now, ("B", "C"))

    def test_lingering_shunned_inference_connection_is_cleared_without_blaming_new_exit(self):
        self.g.cycle()
        self.g.tail.new_lines()
        self.state.add_region("A", self.t[0])                  # A was already shunned earlier
        self.fake.now = "B"
        self.fake.conn("stuck-A", "A")
        self.fake.conns[-1]["metadata"]["host"] = "daily-cloudcode-pa.googleapis.com"
        self.fake.conn("ok-B", "B")
        self.fake.conns[-1]["metadata"]["host"] = "daily-cloudcode-pa.googleapis.com"
        self.append_log("agent executor error: HTTP 400 User location is not supported")
        self.assertTrue(self.g.check_log("B"))
        self.assertNotIn("B", self.state.region)               # innocent new exit B is NOT penalised
        self.assertEqual(self.fake.deleted_conns, ["stuck-A"]) # lingering connection on shunned exit A is cleared
        self.g.cycle(probe=False)
        self.assertEqual(self.fake.now, "B")

    def test_ambiguous_region_rejection_penalises_nobody_and_keeps_routing(self):
        self.g.cycle()
        self.g.tail.new_lines()
        self.fake.conn("login", "B")
        self.fake.conns[-1]["metadata"]["host"] = "daily-cloudcode-pa.googleapis.com"
        self.append_log("agent executor error: HTTP 400 User location is not supported")
        self.assertTrue(self.g.check_log("A"))              # mixed routes: cannot tell which exit failed
        self.assertEqual(self.state.region, {})
        self.g.cycle(probe=False)
        self.assertIn(self.fake.now, self.fake.nodes)

    def test_null_connections_from_mihomo_do_not_crash_the_log_check(self):
        self.fake.conns = None                              # mihomo sends "connections": null when nothing is open
        self.assertEqual(self.g.agy_conns(), [])
        self.g.cycle()
        self.assertFalse(self.g.check_log("A"))

    def test_status_file_is_published_for_the_top_bar_badge_and_leaks_nothing(self):
        self.g.cycle()
        status_file = os.path.join(self.dir, "status.json")
        with open(status_file, encoding="utf8") as f:
            doc = json.load(f)
        self.assertEqual(doc["level"], "ok")
        self.assertEqual(doc["selected"], "A")
        self.assertEqual((doc["healthy"], doc["total"], doc["shunned"]), (3, 3, 0))
        self.assertIsInstance(doc["latency_ms"], int)
        self.assertEqual(oct(os.stat(status_file).st_mode & 0o777), "0o600")
        self.state.add_region("A", self.t[0])                 # the pinned exit gets refused by Google
        self.g.cycle(probe=False)
        with open(status_file, encoding="utf8") as f:
            doc = json.load(f)
        self.assertEqual(doc["selected"], self.fake.now)
        self.assertEqual(doc["shunned"], 1)
        self.assertEqual(doc["level"], "ok")                  # it already moved to a clean exit
        self.fake.down.update(self.fake.nodes)
        self.g.cycle()
        with open(status_file, encoding="utf8") as f:
            doc = json.load(f)
        self.assertEqual((doc["level"], doc["reason"]), ("bad", "local-network"))
        with open(status_file, encoding="utf8") as f:
            raw = f.read()
        for secret in ("http", "password", "uuid", self.dir):
            self.assertNotIn(secret, raw.lower().replace("healthy", ""))

    def test_dry_run_publishes_nothing(self):
        g = self.mod.Guardian(self.api, self.cfg, self.state, dry_run=True)
        g.cycle()
        self.assertFalse(os.path.exists(os.path.join(self.dir, "status.json")))

    def test_run_waits_for_the_controller_instead_of_exiting(self):
        calls = {"n": 0}

        def flaky(cfg):
            calls["n"] += 1
            return (self.api, "ok") if calls["n"] >= 3 else (None, "no mihomo controller found")
        with mock.patch.object(self.mod, "detect_controller", side_effect=flaky), \
                mock.patch.object(self.mod.time, "sleep"), \
                mock.patch.object(self.mod.sys, "argv", ["agy-guardian", "run", "--once", "--dry-run"]), \
                mock.patch.object(self.mod, "app_dirs", return_value=(self.dir, self.dir)), \
                mock.patch.object(self.mod, "load_config", return_value=self.cfg):
            with self.assertRaises(SystemExit):
                self.mod.main()
        self.assertEqual(calls["n"], 1)                     # --once keeps the old fail-fast behaviour
        calls["n"] = 0
        with mock.patch.object(self.mod, "detect_controller", side_effect=flaky), \
                mock.patch.object(self.mod.time, "sleep"), \
                mock.patch.object(self.mod.Guardian, "run", lambda *a, **k: None), \
                mock.patch.object(self.mod.sys, "argv", ["agy-guardian", "run"]), \
                mock.patch.object(self.mod, "app_dirs", return_value=(self.dir, self.dir)), \
                mock.patch.object(self.mod, "load_config", return_value=self.cfg):
            self.mod.main()
        self.assertEqual(calls["n"], 3)                     # the service waits until the client is up

    def test_region_rejected_node_is_shunned_for_hours_not_seconds(self):
        self.g.cycle()
        self.g.tail.new_lines()
        self.append_log('E1202 18:00:35.432941 1 errorreport.go:282] agent executor error: transport error (InvalidArgument, HTTP 400): User location is not supported for the API use.')
        self.assertTrue(self.g.check_log("A"))
        self.t[0] += 600                                    # well past the 90 s stream-failure penalty
        self.assertGreater(self.g.penalty_until("A", self.t[0]), self.t[0])
        self.t[0] += self.cfg["region_penalty_seconds"]
        self.assertLessEqual(self.g.penalty_until("A", self.t[0]), self.t[0])
        reloaded = self.mod.State(self.state.path)          # and it survives a service restart
        self.assertIn("A", reloaded.region)

    def test_cn_403_fetch_config_noise_is_not_a_region_rejection(self):
        self.g.cycle()
        self.g.tail.new_lines()
        self.append_log('W1202 17:57:44.581730 1 aicode_fallback.go:117] AICode request for fetch_config failed (PERMISSION_DENIED (code 403): Your location is not eligible for this service at this time. Detected location: CN.); falling back to CCPA')
        self.assertFalse(self.g.check_log("A"))

    def test_no_healthy_node_outside_an_outage_rejects_new_connections(self):
        self.g.cycle()
        self.g.hist = {n: self.mod.deque([False, False], maxlen=6) for n in "ABC"}
        self.g.penalty_until = lambda n, now: 0
        self.g.cycle(probe=False)
        self.assertEqual(self.fake.now, "REJECT")

    def test_idle_survival_tier_beats_latency_but_only_after_stable_history(self):
        self.state.idle = {"C": {"s": 165, "cap": True}, "B": {"s": 50, "cap": False}}
        self.g.cycle()
        self.assertEqual(self.fake.now, "A")           # not promoted on a single good probe
        for _ in range(6):
            self.g.cycle()
        self.assertEqual(self.fake.now, "C")           # tier 0 (idle-proof) wins
        self.assertEqual(self.fake.deleted_conns, [])    # an upgrade must not cut live connections

    def test_idle_failing_node_is_last_resort(self):
        self.state.idle = {"B": {"s": 40, "cap": False}}
        self.fake.down.add("A")
        self.g.cycle()
        self.g.cycle()
        self.assertEqual(self.fake.now, "C")           # B is fastest but cuts idle streams

    def test_order_hint_breaks_ties(self):
        self.cfg["order"] = ["C", "B"]
        self.g.cycle()
        self.fake.down.add("A")
        self.g.cycle()
        self.g.cycle()
        self.assertEqual(self.fake.now, "C")

    # ---- log feedback
    def test_log_failure_penalises_current_node_and_fails_over(self):
        self.g.cycle()
        self.g.tail.new_lines()                          # position at EOF like a running daemon
        self.fake.conn("agy-on-A", "A")
        self.append_log('E1202 14:00:00.000000 1 run.go:308] Run: attempt 1 failed (stream reading error: unexpected EOF), retrying in 4s')
        self.assertTrue(self.g.check_log("A"))
        self.assertEqual(len(self.state.recent_strikes("A", self.t[0])), 1)
        self.g.cycle(probe=False)
        self.assertNotEqual(self.fake.now, "A")
        self.assertEqual(self.fake.deleted_conns, [])

    def test_auth_on_ordinary_route_does_not_affect_generation_feedback(self):
        self.g.cycle()
        self.g.tail.new_lines()
        self.fake.conn("login", "B")
        self.fake.conns[-1]["metadata"]["host"] = "www.googleapis.com"
        self.fake.conns[-1]["chains"] = ["B", "MainSelector"]
        self.append_log('Get "https://www.googleapis.com/oauth2/v2/userinfo": EOF')
        self.assertFalse(self.g.check_log("A"))
        self.assertFalse(self.state.recent_strikes("A", self.t[0]))
        self.append_log("agent executor error: HTTP 400 User location is not supported")
        self.assertTrue(self.g.check_log("A"))
        self.assertFalse(self.state.region_stop.exists())
        self.assertIn("A", self.state.region)

    def test_late_errors_from_draining_streams_cannot_penalise_new_exit(self):
        self.g.cycle()
        self.g.tail.new_lines()
        self.fake.conn("old-stream", "A")
        self.fake.down.add("A")
        self.g.cycle()
        self.g.cycle()
        self.assertEqual(self.fake.now, "B")
        self.append_log('W1202 14:00:01.000000 1 x.go:1] Get "https://www.googleapis.com/oauth2/v2/userinfo": EOF')
        self.assertFalse(self.g.check_log(self.fake.now))
        self.t[0] += 60
        self.append_log("agent executor error: HTTP 400 User location is not supported")
        self.assertTrue(self.g.check_log(self.fake.now))
        self.g.cycle(probe=False)
        self.assertNotEqual(self.fake.now, "REJECT")        # keeps routing on a remaining exit
        self.assertEqual(self.state.region, {})  # mixed routes cannot identify the failing exit

    def test_region_cooldown_is_never_relaxed_to_pick_a_rejected_backup(self):
        self.g.cycle()
        for node in self.fake.nodes:
            self.state.add_region(node, self.t[0])
        self.fake.down.add("A")
        self.g.cycle()
        self.g.cycle()
        self.assertEqual(self.fake.puts, ["REJECT"])

    def test_transport_cooldowns_block_all_new_connections_until_a_healthy_exit_expires(self):
        self.g.cycle()
        self.fake.conn("open", "A")
        for n in self.fake.nodes:
            self.state.add_strike(n, self.t[0])
        self.g.cycle()
        self.assertEqual(self.fake.now, "REJECT")
        self.t[0] += 45
        for n in ("A", "B"):
            self.state.add_strike(n, self.t[0])
        self.t[0] += 46
        self.g.cycle()
        self.assertEqual(self.fake.now, "C")
        self.assertEqual(self.fake.deleted_conns, [])

    def test_region_refusal_during_probes_preempts_a_pending_switch(self):
        self.fake.down.add("A")
        self.g.cycle()
        probe = self.g.run_probes
        def while_probing(nodes, **kwargs):
            self.append_log("agent executor error: HTTP 400 User location is not supported")
            return probe(nodes, **kwargs)
        with mock.patch.object(self.g, "run_probes", side_effect=while_probing):
            self.g.cycle()
        self.assertIn("A", self.state.region)               # the refused exit is shunned ...
        self.assertEqual(self.fake.puts, ["B"])             # ... and traffic moves to the best remaining exit

    def test_recent_verified_generation_ranks_before_idle_alone_and_expires(self):
        self.state.idle = {"B": {"s": 165}, "C": {"s": 165}}
        receipt = self.state.generation_receipt("C")
        receipt.parent.mkdir()
        receipt.touch()
        os.utime(receipt, (self.t[0], self.t[0]))
        self.fake.down.add("A")
        self.g.cycle()
        self.g.cycle()
        self.assertEqual(self.fake.now, "C")
        self.assertEqual(self.g.tier("C", self.t[0] + 86400), 0)
        self.state.idle["C"] = {"s": 45, "ts": self.t[0] + 2}
        self.assertEqual(self.g.tier("C", self.t[0] + 3), 2)
        self.state.add_region("C", self.t[0] + 3)
        self.assertGreater(self.g.penalty_until("C", self.t[0] + 3), self.t[0] + 3)

    def test_generation_check_requires_exact_completed_reply_and_private_route(self):
        core_log = Path(self.dir, "core.log")
        route = "[TCP] 127.0.0.1:1234 --> daily-cloudcode-pa.googleapis.com:443 using " + self.mod.VERIFICATION_EXIT
        def reply(args, **options):
            self.assertEqual(options["env"]["HTTPS_PROXY"], "http://127.0.0.1:2345")
            token = args[-1].split()[3].split(".")[0]
            return self.mod.subprocess.CompletedProcess(args, 0, token.encode() + b"\n")
        with mock.patch.object(self.mod.subprocess, "run", side_effect=reply):
            core_log.write_text("")
            self.assertFalse(self.mod.verify_generation(2345, core_log))
            core_log.write_text("[TCP] dial failed --> daily-cloudcode-pa.googleapis.com:443 error: timeout\n")
            self.assertFalse(self.mod.verify_generation(2345, core_log))
            core_log.write_text(route.replace(self.mod.VERIFICATION_EXIT, "DIRECT"))
            self.assertFalse(self.mod.verify_generation(2345, core_log))
            core_log.write_text(route)
            self.assertTrue(self.mod.verify_generation(2345, core_log))
        with mock.patch.object(self.mod.subprocess, "run", return_value=self.mod.subprocess.CompletedProcess([], 0, b"")):
            self.assertFalse(self.mod.verify_generation(2345, core_log))

    def test_isolated_verifier_writes_receipt_only_after_routed_reply_and_long_hold(self):
        binary = self.mod.find_mihomo_bin()
        if not binary:
            self.skipTest("no mihomo binary available")
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML unavailable")

        class Upstream(http.server.BaseHTTPRequestHandler):
            def do_CONNECT(self):
                self.send_response_only(200)
                self.end_headers()
                if self.rfile.read(1) == b"x":
                    self.wfile.write(b"y")

        def model_turn(args, **options):
            port = urllib.parse.urlsplit(options["env"]["HTTPS_PROXY"]).port
            with socket.create_connection(("127.0.0.1", port), timeout=4) as sock:
                sock.sendall(b"CONNECT daily-cloudcode-pa.googleapis.com:443 HTTP/1.1\r\nHost: daily-cloudcode-pa.googleapis.com:443\r\n\r\n")
                self.assertIn(b"200", sock.recv(4096))
                sock.sendall(b"x")
                self.assertEqual(sock.recv(1), b"y")
            return self.mod.subprocess.CompletedProcess(args, 0, args[-1].split()[3].rstrip(".").encode())

        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Upstream) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                config = Path(self.dir, "fixture.yaml")
                config.write_text(yaml.safe_dump({"proxies": [{"name": "A", "type": "http", "server": "127.0.0.1",
                                                               "port": server.server_port}]}))
                args = argparse.Namespace(verify_generation="A", cap=165, rc=config, mihomo_bin=binary)
                cfg = dict(self.cfg, controller=self.api.controller)
                with mock.patch.object(shutil, "which", return_value=binary), mock.patch.object(self.mod.subprocess, "run", side_effect=model_turn) as cli:
                    with mock.patch.object(self.mod, "_idle_hold", return_value=(165, True)):
                        self.mod.deep_profile(cfg, self.state, args)
                    self.assertTrue(self.state.verified("A", time.time()))
                    with mock.patch.object(self.mod, "_idle_hold", return_value=(50, False)), self.assertRaises(SystemExit):
                        self.mod.deep_profile(cfg, self.state, args)
                    self.assertFalse(self.state.verified("A", time.time()))
                    cli.assert_called_once()
            finally:
                server.shutdown()
        self.assertEqual(self.fake.puts, [])
        self.assertEqual(self.fake.deleted_conns, [])

    def test_unrelated_log_noise_is_not_a_strike(self):
        self.g.cycle()
        self.g.tail.new_lines()
        self.append_log('E1202 14:00:00.000000 1 client.go:148] Post "https://play.googleapis.com/log": unexpected EOF')
        self.append_log('W1202 14:00:00.000000 1 aicode.go:1] PERMISSION_DENIED (code 403): Your location is not eligible')
        self.assertFalse(self.g.check_log("A"))

    def test_log_rotation_is_followed(self):
        tail = self.mod.LogTail(self.log_path)
        tail.new_lines()
        os.remove(self.log_path)
        self.append_log("fresh line after app restart")
        self.assertEqual(tail.new_lines(), ["fresh line after app restart"])

    # ---- penalties
    def test_penalty_backs_off_exponentially_and_is_capped(self):
        now = self.t[0]
        for k, expect in enumerate([90, 180, 360], start=1):
            self.state.add_strike("A", now)
            self.assertAlmostEqual(self.g.penalty_until("A", now) - now, expect, delta=1, msg="strike #%d" % k)
        for _ in range(20):
            self.state.add_strike("A", now)
        self.assertLessEqual(self.g.penalty_until("A", now) - now, self.cfg["penalty_max_seconds"] + 1)

    def test_idle_measurements_from_another_process_are_adopted_and_never_clobbered(self):
        # `deep-profile` is a separate process that writes state.json while the service keeps running.
        self.state.idle = {"A": {"s": 50, "cap": False, "ts": 100}}
        other = self.mod.State(self.state.path)
        other.idle = {"A": {"s": 165, "cap": True, "ts": 200}, "B": {"s": 55, "cap": False, "ts": 200}}
        other.save()
        self.g.cycle()                                       # the running guardian picks the fresher data up ...
        self.assertEqual(self.state.idle["A"]["s"], 165)
        self.assertEqual(self.state.idle["B"]["s"], 55)
        self.state.add_strike("C", self.t[0])                # ... and its own save() must not erase it
        on_disk = self.mod.State(self.state.path)
        self.assertEqual(on_disk.idle["A"]["s"], 165)
        self.assertEqual(len(on_disk.recent_strikes("C", self.t[0])), 1)
        self.state.idle["A"] = {"s": 10, "cap": False, "ts": 50}       # an OLDER local value never wins
        self.state.refresh_idle()
        self.assertEqual(self.state.idle["A"]["s"], 165)

    def test_strikes_expire_after_24h_and_persist_across_restarts(self):
        self.state.add_strike("A", self.t[0])
        reloaded = self.mod.State(self.state.path)
        self.assertEqual(len(reloaded.recent_strikes("A", self.t[0])), 1)
        self.assertEqual(len(reloaded.recent_strikes("A", self.t[0] + 90000)), 0)

    # ---- lifecycle
    def test_dry_run_changes_nothing(self):
        g = self.mod.Guardian(self.api, self.cfg, self.state, dry_run=True)
        self.fake.down.add("A")
        g.cycle()
        self.assertEqual(self.fake.puts, [])
        self.assertEqual(self.fake.now, "A")

    def test_clean_exit_keeps_selector_and_never_releases_to_native_fallback(self):
        self.g.run(once=True)
        self.assertEqual(self.fake.now, "A")
        self.assertEqual(self.fake.deletes, [])

    def test_inject_fail_marks_node_down(self):
        g = self.mod.Guardian(self.api, self.cfg, self.state, inject_fail=["A"])
        g.cycle()
        self.assertNotEqual(self.fake.now, "A")

    def test_idle_mode_when_no_antigravity_connections(self):
        self.g.cycle()
        self.t[0] += 1000
        self.g.cycle()
        self.assertFalse(self.g.active)
        self.fake.conn("c", "A")
        self.g.cycle()
        self.assertTrue(self.g.active)

    def test_controller_detection_reports_unreachable(self):
        cfg = dict(self.mod.DEFAULTS, controller="unix:/nonexistent/sock")
        with mock.patch.object(self.mod.Client, "request", return_value=(0, {})):
            cl, note = self.mod.detect_controller(cfg)
        self.assertIsNone(cl)
        self.assertIn("no mihomo controller", note)


if __name__ == "__main__":
    unittest.main()
