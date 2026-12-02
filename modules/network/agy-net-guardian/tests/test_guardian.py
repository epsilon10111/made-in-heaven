"""Offline tests for agy-guardian. A fake mihomo controller (HTTP over a unix socket) stands in for the
real proxy client, so nothing here touches a real network or a real proxy configuration.

Run:  python3 -m unittest discover -s modules/network/agy-net-guardian/tests -v
"""
import http.server
import importlib.machinery
import importlib.util
import json
import os
import socketserver
import tempfile
import threading
import time
import unittest
import urllib.parse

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
        self.now, self.fixed = "A", ""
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
                    outer.fixed = outer.now = body["name"]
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
                    outer.fixed = ""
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
        p[self.GROUP] = {"type": "Fallback", "now": self.now, "fixed": self.fixed,
                         "all": list(self.nodes) + ["剩余流量：1GB", "DIRECT", "MainSelector"]}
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
        self.assertEqual(self.fake.fixed, "A")           # stability: keep the client's healthy choice

    def test_failover_picks_fastest_healthy_and_kills_only_antigravity_conns_on_bad_node(self):
        self.g.cycle()
        self.fake.conn("agy-on-A", "A")
        self.fake.conn("other-on-A", "A", path="/usr/bin/curl")
        self.fake.conn("agy-on-C", "C")
        self.fake.down.add("A")
        self.g.cycle()
        self.assertEqual(self.fake.fixed, "B")           # B is faster than C
        self.assertEqual(self.fake.deleted_conns, ["agy-on-A"])

    def test_auth_blocked_node_is_unhealthy_even_if_inference_answers(self):
        self.fake.auth_blocked.add("A")
        self.g.cycle()
        self.assertNotEqual(self.fake.fixed, "A")
        self.assertIn(self.fake.fixed, ("B", "C"))

    def test_no_healthy_node_releases_the_pin(self):
        self.g.cycle()
        self.assertEqual(self.fake.fixed, "A")
        self.fake.down.update(self.fake.nodes)
        self.g.cycle()
        self.assertEqual(self.fake.fixed, "")

    def test_idle_survival_tier_beats_latency_but_only_after_stable_history(self):
        self.state.idle = {"C": {"s": 165, "cap": True}, "B": {"s": 50, "cap": False}}
        self.g.cycle()
        self.assertEqual(self.fake.fixed, "A")           # not promoted on a single good probe
        for _ in range(6):
            self.g.cycle()
        self.assertEqual(self.fake.fixed, "C")           # tier 0 (idle-proof) wins
        self.assertEqual(self.fake.deleted_conns, [])    # an upgrade must not cut live connections

    def test_idle_failing_node_is_last_resort(self):
        self.state.idle = {"B": {"s": 40, "cap": False}}
        self.fake.down.add("A")
        self.g.cycle()
        self.assertEqual(self.fake.fixed, "C")           # B is fastest but cuts idle streams

    def test_order_hint_breaks_ties(self):
        self.cfg["order"] = ["C", "B"]
        self.g.cycle()
        self.fake.down.add("A")
        self.g.cycle()
        self.assertEqual(self.fake.fixed, "C")

    # ---- log feedback
    def test_log_failure_penalises_current_node_and_fails_over(self):
        self.g.cycle()
        self.g.tail.new_lines()                          # position at EOF like a running daemon
        self.fake.conn("agy-on-A", "A")
        self.append_log('E1202 14:00:00.000000 1 run.go:308] Run: attempt 1 failed (stream reading error: unexpected EOF), retrying in 4s')
        self.assertTrue(self.g.check_log("A"))
        self.assertEqual(len(self.state.recent_strikes("A", self.t[0])), 1)
        self.g.cycle(probe=False)
        self.assertNotEqual(self.fake.fixed, "A")
        self.assertEqual(self.fake.deleted_conns, ["agy-on-A"])

    def test_errors_caused_by_our_own_kill_are_ignored_for_a_grace_window(self):
        self.g.cycle()
        self.g.tail.new_lines()
        self.fake.down.add("A")
        self.g.cycle()                                   # fail over, sets the grace window
        self.append_log('W1202 14:00:01.000000 1 x.go:1] Get "https://www.googleapis.com/oauth2/v2/userinfo": EOF')
        self.assertFalse(self.g.check_log(self.fake.fixed))
        self.t[0] += 10
        self.append_log('W1202 14:00:11.000000 1 x.go:1] Get "https://www.googleapis.com/oauth2/v2/userinfo": EOF')
        self.assertTrue(self.g.check_log(self.fake.fixed))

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
        self.assertEqual(self.fake.fixed, "")

    def test_release_clears_the_pin(self):
        self.g.cycle()
        self.g.release()
        self.assertEqual(self.fake.fixed, "")

    def test_inject_fail_marks_node_down(self):
        g = self.mod.Guardian(self.api, self.cfg, self.state, inject_fail=["A"])
        g.cycle()
        self.assertNotEqual(self.fake.fixed, "A")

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
        cl, note = self.mod.detect_controller(cfg)
        if cl is None:
            self.assertIn("no mihomo controller", note)


if __name__ == "__main__":
    unittest.main()
