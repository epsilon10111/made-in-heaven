"""Tests for install.py: pure text helpers + an end-to-end run against a throw-away mihomo instance.

The end-to-end class starts its own isolated mihomo (fake `direct` nodes, fake subscription URL) in a temp
dir - it never touches the real Clash Verge profile, controller or service. It is skipped when no mihomo
binary can be found.

Run:  python3 -m unittest discover -s modules/network/agy-net-guardian/tests -v
"""
import importlib.machinery
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
MOD = os.path.abspath(os.path.join(HERE, ".."))
INSTALL = os.path.join(MOD, "install.py")


def load_installer():
    loader = importlib.machinery.SourceFileLoader("agy_install", INSTALL)
    spec = importlib.util.spec_from_loader("agy_install", loader)
    m = importlib.util.module_from_spec(spec)
    loader.exec_module(m)
    return m


I = load_installer()
FAKE_URL = "https://example.invalid/sub?token=FAKE-TOKEN-DO-NOT-LEAK"


class TextHelperTests(unittest.TestCase):
    def test_derive_roots_matches_real_installs_only(self):
        exes = ["/home/u/.local/opt/antigravity/antigravity",
                "/Applications/Antigravity.app/Contents/MacOS/Antigravity",
                "C:\\Users\\u\\AppData\\Local\\Programs\\Antigravity\\Antigravity.exe",
                "/home/u/antigravity-notes/.venv/bin/python",       # a project dir that merely contains the word
                "/usr/bin/node", "/opt/with,comma/antigravity/antigravity"]
        self.assertEqual(I.derive_roots(exes), [
            "/home/u/.local/opt/antigravity",
            "/Applications/Antigravity.app",
            "C:\\Users\\u\\AppData\\Local\\Programs\\Antigravity"])

    def test_parse_profiles_never_exposes_urls(self):
        text = textwrap.dedent("""\
            current: R1
            items:
            - uid: Merge
              type: merge
              file: Merge.yaml
            - uid: R1
              type: remote
              file: R1.yaml
              url: %s
              option:
                merge: M1
            - uid: M1
              type: merge
              file: M1.yaml
            """ % FAKE_URL)
        cur, items = I.parse_profiles(text)
        self.assertEqual(cur, "R1")
        self.assertEqual(items["Merge"]["file"], "Merge.yaml")
        self.assertEqual(items["R1"]["merge"], "M1")
        self.assertNotIn("FAKE-TOKEN", json.dumps(items))

    def test_block_roundtrip_is_idempotent_and_reversible(self):
        original = "# my merge\ntcp-concurrent: true\ndns:\n  ipv6: true\n"
        block = I.render_block("Antigravity", "(?i)expire", ["/opt/antigravity"])
        once = I.apply_block(original, block)
        twice = I.apply_block(once, block)
        self.assertEqual(once, twice)
        self.assertEqual(once.count(I.MARK_BEGIN), 1)
        self.assertEqual(I.strip_block(once).strip(), original.strip())
        self.assertTrue(once.startswith(original))

    def test_block_is_valid_yaml_with_expected_shape(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML not installed")
        block = I.render_block("Antigravity", "(?i)剩余|expire", ["/opt/anti gravity", "C:\\Programs\\Antigravity"])
        d = yaml.safe_load(block)
        g = d["prepend-proxy-groups"][0]
        self.assertEqual((g["name"], g["type"], g["include-all"]), ("Antigravity", "select", True))
        self.assertEqual(g["exclude-filter"], "(?i)剩余|expire")
        rules = d["prepend-rules"]
        self.assertTrue(rules[0].endswith(",REJECT"))
        auth = "(NETWORK,TCP),(DST-PORT,443),(OR,(%s))" % ",".join(
            "(DOMAIN,%s)" % h for h in I.G.AUTH_HOSTS)
        for process in ("PROCESS-NAME,language_server", r"PROCESS-PATH-REGEX,(?i)^C:\\Programs\\Antigravity"):
            self.assertIn("AND,((%s),(NOT,((AND,(%s))))),Antigravity" % (process, auth), rules)
        self.assertIn("DOMAIN,daily-cloudcode-pa.googleapis.com,Antigravity", rules)

    def test_conflict_detection_ignores_our_own_block(self):
        block = I.render_block("Antigravity", "x", [])
        with_block = I.apply_block("a: 1\n", block)
        self.assertEqual(I.find_conflicts(I.strip_block(with_block)), [])
        self.assertEqual(I.find_conflicts("prepend-rules:\n  - DIRECT\n"), ["prepend-rules"])
        self.assertEqual(I.find_conflicts("#prepend-rules:\nfoo: 1\n"), [])

    def test_hot_insert_matches_the_files_own_indent_and_is_reversible(self):
        for indent in ("", "  "):
            rt = "mode: rule\nproxy-groups:\n%s- name: Main\n%s  type: select\nrules:\n%s- MATCH,Main\n" % (indent, indent, indent)
            out = I.hot_insert(rt, "Antigravity", "x", ["/opt/antigravity"])
            self.assertIn("%s- {name: \"Antigravity\"" % indent, out)
            lines = out.split("\n")
            self.assertTrue(lines[lines.index("rules:") + 1].startswith(indent + "- "))
            again = I.hot_insert(out, "Antigravity", "x", ["/opt/antigravity"])      # re-apply = no duplicates
            self.assertEqual(out, again)
            self.assertEqual(I.hot_remove(out), rt.rstrip("\n") + "\n" if not rt.endswith("\n\n") else rt)

    def test_hot_insert_refuses_unexpected_layout(self):
        with self.assertRaises(ValueError):
            I.hot_insert("rules: []\nproxy-groups: []\n", "G", "x", [])

    def test_upgrade_preserves_unrelated_regenerated_verge_entries(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML unavailable")
        old = {"name": "Antigravity", "type": "fallback", "include-all": True}
        main = {"name": "Main", "type": "select", "proxies": ["DIRECT"]}
        rule = "PROCESS-NAME,language_server,Antigravity"
        managed = {"prepend-proxy-groups": [old], "prepend-rules": [rule]}
        merge = I.MARK_BEGIN + "\n" + yaml.safe_dump(managed) + I.MARK_END + "\n"
        runtime = dict(managed, rules=[rule, "MATCH,Main"])
        runtime["proxy-groups"] = [main, old]
        with self.assertRaises(ValueError):
            I.remove_materialized_prefix(yaml.safe_dump(runtime), merge)  # shared YAML anchor
        stripped = I.remove_materialized_prefix(yaml.safe_dump(json.loads(json.dumps(runtime))), merge)
        self.assertEqual(yaml.safe_load(stripped), {"rules": ["MATCH,Main"], "proxy-groups": [main]})
        runtime["proxy-groups"][1] = dict(old, timeout=1234)
        with self.assertRaises(ValueError):
            I.remove_materialized_prefix(yaml.safe_dump(runtime), merge)

    def test_regex_escape_is_valid_for_go_re2_style(self):
        self.assertEqual(I.escape_re("/a b/c.d+(x)"), "/a b/c\\.d\\+\\(x\\)")


def mihomo_bin():
    sys.path.insert(0, os.path.join(MOD, "bin"))
    return I.G.find_mihomo_bin()


@unittest.skipUnless(mihomo_bin(), "no mihomo binary available")
class EndToEndTests(unittest.TestCase):
    RUNTIME = textwrap.dedent("""\
        mode: rule
        log-level: warning
        external-controller-unix: {sock}
        proxies:
        - name: node-1
          type: direct
        - name: node-2
          type: direct
        - name: "剩余流量：9 GB"
          type: direct
        proxy-groups:
        - name: Main
          type: select
          proxies:
          - node-1
          - node-2
        rules:
        - MATCH,Main
        """)

    def make_env(self, merge_text="# user merge\ntcp-concurrent: true\n", extra_groups=""):
        self.tmp = tempfile.mkdtemp(prefix="agy-e2e-")
        self.v = os.path.join(self.tmp, "verge")
        os.makedirs(os.path.join(self.v, "profiles"))
        self.sock = os.path.join(self.v, "ctl.sock")
        self.home = os.path.join(self.tmp, "home")
        self.bin = os.path.join(self.tmp, "bin")
        with open(os.path.join(self.v, "profiles.yaml"), "w") as f:
            f.write("current: R1\nitems:\n- uid: Merge\n  type: merge\n  file: Merge.yaml\n"
                    "- uid: R1\n  type: remote\n  file: R1.yaml\n  url: %s\n  option:\n    merge: M1\n"
                    "- uid: M1\n  type: merge\n  file: M1.yaml\n" % FAKE_URL)
        self.merge = os.path.join(self.v, "profiles", "Merge.yaml")
        with open(self.merge, "w") as f:
            f.write(merge_text)
        rt = self.RUNTIME.format(sock=self.sock)
        if extra_groups:
            rt = rt.replace("proxy-groups:\n", "proxy-groups:\n" + extra_groups)
        self.runtime = os.path.join(self.v, "clash-verge.yaml")
        with open(self.runtime, "w") as f:
            f.write(rt)
        self.proc = subprocess.Popen([mihomo_bin(), "-d", self.v, "-f", self.runtime],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        for _ in range(60):
            if os.path.exists(self.sock) or self.proc.poll() is not None:
                break
            time.sleep(0.2)
        if self.proc.poll() is not None:                 # only read stderr once the process has exited
            self.fail("sandbox mihomo failed to start: %s" % self.proc.stderr.read()[-300:])
        # Safety rails: a fake `systemctl` first on PATH + a sandbox unit dir, so no test can ever stop,
        # disable or delete the developer's real agy-guardian service.
        self.units = os.path.join(self.tmp, "units")
        shim_dir = os.path.join(self.tmp, "shim")
        os.makedirs(shim_dir)
        self.shim_log = os.path.join(self.tmp, "systemctl.log")
        with open(os.path.join(shim_dir, "systemctl"), "w") as f:
            f.write('#!/bin/sh\necho "$@" >> "$SHIM_LOG"\nexit 0\n')
        os.chmod(os.path.join(shim_dir, "systemctl"), 0o755)
        self.env = dict(os.environ, AGY_GUARDIAN_HOME=self.home, SHIM_LOG=self.shim_log,
                        PATH=shim_dir + os.pathsep + os.environ.get("PATH", ""))
        self.api = I.G.Client("unix:" + self.sock)

    def real_unit_fingerprint(self):
        p = os.path.expanduser("~/.config/systemd/user/agy-guardian.service")
        return (True, os.stat(p).st_mtime_ns) if os.path.exists(p) else (False, None)

    def setUp(self):
        self._real_unit_before = self.real_unit_fingerprint()

    def tearDown(self):
        proc = getattr(self, "proc", None)
        if proc and proc.poll() is None:
            proc.terminate()
            proc.wait(5)
        if proc and proc.stderr:
            proc.stderr.close()
        shutil.rmtree(getattr(self, "tmp", ""), ignore_errors=True)
        # tripwire: the developer's real service unit must be exactly as it was
        self.assertEqual(self.real_unit_fingerprint(), self._real_unit_before,
                         "a test modified the REAL systemd unit - isolation is broken")

    def run_install(self, *flags, service=False):
        extra = [] if service else ["--no-service"]
        return subprocess.run([sys.executable, "-I", INSTALL, "--controller", "unix:" + self.sock,
                               "--verge-dir", self.v, "--bin-dir", self.bin, "--unit-dir", self.units, *extra, *flags],
                              capture_output=True, text=True, env=self.env, timeout=120)

    def shim_calls(self):
        return self.read(self.shim_log).splitlines() if os.path.exists(self.shim_log) else []

    def read(self, p):
        with open(p, encoding="utf8") as f:
            return f.read()

    def test_plan_changes_nothing(self):
        self.make_env()
        before = (self.read(self.merge), self.read(self.runtime))
        r = self.run_install()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PLAN", r.stdout)
        self.assertEqual((self.read(self.merge), self.read(self.runtime)), before)
        self.assertFalse(os.path.exists(os.path.join(self.bin, "agy-guardian")))

    def test_apply_idempotent_secret_safe_and_uninstall(self):
        self.make_env()
        r = self.run_install("--apply")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("FAKE-TOKEN", r.stdout + r.stderr)            # subscription URL never printed
        # persistent edit: global Merge.yaml, original content kept, backup made
        merged = self.read(self.merge)
        self.assertIn("tcp-concurrent: true", merged)
        self.assertEqual(merged.count(I.MARK_BEGIN), 1)
        self.assertTrue([f for f in os.listdir(os.path.join(self.v, "profiles")) if ".mih-backup-" in f])
        self.assertNotIn("FAKE-TOKEN", merged)
        # live in mihomo: group discovers the subscription's nodes and drops the info pseudo-node
        st, g = self.api.request("GET", "/proxies/Antigravity")
        self.assertEqual(st, 200)
        self.assertEqual(g["type"], "Selector")
        self.assertEqual(g["now"], "REJECT")
        self.assertEqual(g["all"], ["REJECT", "node-1", "node-2"])
        st, rules = self.api.request("GET", "/rules")
        payloads = [x["payload"] + "->" + x["proxy"] for x in rules["rules"]]
        self.assertTrue(any(p.endswith("->REJECT") for p in payloads[:3]))
        self.assertTrue(any(r["type"] == "AND" and r["proxy"] == "Antigravity" for r in rules["rules"]))
        self.assertIn("daily-cloudcode-pa.googleapis.com->Antigravity", payloads)
        # guardian installed + config written, local only
        self.assertTrue(os.access(os.path.join(self.bin, "agy-guardian"), os.X_OK))
        conf = os.path.join(self.home, "config.json")
        self.assertEqual(oct(os.stat(conf).st_mode & 0o777), "0o600")
        # the installed guardian can talk to this controller
        s = subprocess.run([sys.executable, "-I", os.path.join(self.bin, "agy-guardian"), "status"],
                           capture_output=True, text=True, env=dict(self.env, AGY_CONTROLLER="unix:" + self.sock), timeout=60)
        self.assertIn("group=Antigravity", s.stdout, s.stdout + s.stderr)
        self.assertIn("now=REJECT", s.stdout)
        self.assertNotIn("剩余流量", s.stdout)
        # idempotent re-run
        r2 = self.run_install("--apply")
        self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
        self.assertEqual(self.read(self.merge).count(I.MARK_BEGIN), 1)
        rt = self.read(self.runtime)
        self.assertEqual(rt.count('"Antigravity"') > 0, True)
        self.assertEqual(sum(1 for l in rt.split("\n") if l.startswith("- {name: \"Antigravity\"")), 1)
        # uninstall restores everything
        u = self.run_install("--apply", "--uninstall")
        self.assertEqual(u.returncode, 0, u.stdout + u.stderr)
        self.assertNotIn(I.MARK_BEGIN, self.read(self.merge))
        self.assertIn("tcp-concurrent: true", self.read(self.merge))
        self.assertNotIn(I.HOT_TAG, self.read(self.runtime))
        self.assertEqual(self.api.request("GET", "/proxies/Antigravity")[0], 404)
        self.assertFalse(os.path.exists(os.path.join(self.bin, "agy-guardian")))

    def test_service_install_and_uninstall_use_systemctl_only_through_the_shim(self):
        self.make_env()
        r = self.run_install("--apply", service=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        unit = self.read(os.path.join(self.units, "agy-guardian.service"))
        self.assertIn("ExecStart=%s -I %s run" % (sys.executable, os.path.join(self.bin, "agy-guardian")), unit)
        self.assertNotIn("{{", unit)                                     # template fully rendered
        self.assertEqual(self.shim_calls(), ["--user daemon-reload", "--user enable agy-guardian.service", "--user restart agy-guardian.service"])
        u = self.run_install("--apply", "--uninstall", service=True)
        self.assertEqual(u.returncode, 0, u.stdout + u.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.units, "agy-guardian.service")))
        self.assertIn("--user disable --now agy-guardian.service", self.shim_calls())

    def test_uninstall_with_no_service_never_touches_the_service(self):
        self.make_env()
        os.makedirs(self.units)
        unit = os.path.join(self.units, "agy-guardian.service")
        with open(unit, "w") as f:
            f.write("[Service]\nExecStart=/bin/true\n")
        r = self.run_install("--apply", "--uninstall")                  # --no-service is added by the helper
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.path.exists(unit), "uninstall --no-service must leave the unit alone")
        self.assertEqual(self.shim_calls(), [])
        self.assertIn("left untouched", r.stdout)

    def test_existing_prepend_rules_in_merge_file_stops_without_touching_it(self):
        self.make_env(merge_text="prepend-rules:\n  - DOMAIN,example.com,DIRECT\n")
        before = self.read(self.merge)
        r = self.run_install("--apply")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("CONFLICT", r.stdout)
        self.assertEqual(self.read(self.merge), before)
        self.assertEqual(self.api.request("GET", "/proxies/Antigravity")[0], 404)

    def test_foreign_group_with_same_name_is_not_overwritten(self):
        self.make_env(extra_groups="- name: Antigravity\n  type: select\n  proxies:\n  - node-1\n")
        before = (self.read(self.merge), self.read(self.runtime))
        r = self.run_install("--apply")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("already exists", r.stdout)
        self.assertEqual((self.read(self.merge), self.read(self.runtime)), before)
        r2 = self.run_install("--apply", "--group", "AgyNet")           # the suggested way out works
        self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
        self.assertEqual(self.api.request("GET", "/proxies/AgyNet")[0], 200)

    def test_config_rejected_by_validation_is_never_applied(self):
        self.make_env()
        before = self.read(self.runtime)
        report = I.Report(True)
        ok = I.hot_apply(self.api, self.runtime, before, before + "\nproxy-groups: [this is: not valid: yaml\n", self.v, report)
        self.assertFalse(ok)
        self.assertEqual(self.read(self.runtime), before)
        self.assertEqual([f for f in os.listdir(self.v) if f.startswith(".mih-validate")], [])   # temp file cleaned up

    def test_failed_reload_restores_the_original_config(self):
        self.make_env()
        before = self.read(self.runtime)

        class FlakyApi:
            def __init__(self):
                self.puts = 0

            def request(self, method, path, body=None, timeout=10):
                if method == "PUT":
                    self.puts += 1
                    return (400, {"message": "boom"}) if self.puts == 1 else (204, {})
                return 200, {}

        api = FlakyApi()
        ok = I.hot_apply(api, self.runtime, before, before + "\n# harmless change\n", self.v, I.Report(True))
        self.assertFalse(ok)
        self.assertEqual(self.read(self.runtime), before)
        self.assertEqual(api.puts, 2)                                    # reload failed, then the original was reloaded


if __name__ == "__main__":
    unittest.main()
