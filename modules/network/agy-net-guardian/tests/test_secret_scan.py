"""Tests for tools/check-no-secrets.py - the scanner that keeps proxy credentials out of the repository.

Everything uses fake data in temp dirs; the real home directory is never read (HOME is redirected).
"""
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCANNER = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", "tools", "check-no-secrets.py"))

FAKE_UUID = "12345678-aaaa-bbbb-cccc-1234567890ab"  # secret-scan: allow
FAKE_HOST = "node7.leaky-airport.example.net"
FAKE_SUB = "https://sub.leaky-airport.example.net/api/v1/client/subscribe?token=abcdef0123456789abcdef0123456789"  # secret-scan: allow


class SecretScanTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="agy-scan-")
        self.repo = os.path.join(self.tmp, "repo")
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(self.repo)
        os.makedirs(self.home)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, name, text):
        with open(os.path.join(self.repo, name), "w", encoding="utf8") as f:
            f.write(text)

    def scan(self, *args, verge_dir=None):
        env = dict(os.environ, HOME=self.home, USER="scanner-test-user", LOGNAME="scanner-test-user")
        cmd = [sys.executable, "-I", SCANNER, "--root", self.repo, *args]
        if verge_dir:
            cmd += ["--verge-dir", verge_dir]
        return subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=60)

    def test_clean_repo_passes(self):
        self.write("README.md", "Use `/home/<user>/.config` or /home/u/x. Subscription: https://example.invalid/sub?token=FAKE-TOKEN\n")
        r = self.scan("--no-local")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_generic_patterns_are_caught_and_masked(self):
        self.write("a.md", "node: vmess://eyJhZGQiOiIxLjIuMy40In0AAAA\n"  # secret-scan: allow
                           "sub: %s\n"
                           "id: %s\n"
                           "secret: abcdefghijklmnopqrstuvwxyz012345\n"  # secret-scan: allow
                           "path: /home/realperson/.config/x\n" % (FAKE_SUB, FAKE_UUID))  # secret-scan: allow
        r = self.scan("--no-local")
        self.assertEqual(r.returncode, 1)
        for kind in ("proxy-uri", "subscription-url", "uuid", "secret-assignment", "home-path"):
            self.assertIn("[%s]" % kind, r.stdout)
        for leaked in ("eyJhZGQ", "abcdef0123456789", FAKE_UUID, "abcdefghijklmnop", "realperson"):
            self.assertNotIn(leaked, r.stdout, "scanner must not echo the secret it found")

    def test_allow_marker_whitelists_a_deliberate_fake(self):
        self.write("t.py", 'FAKE = "%s"  # secret-scan: allow\n' % FAKE_UUID)
        self.assertEqual(self.scan("--no-local").returncode, 0)

    def test_local_denylist_catches_a_leak_no_generic_pattern_would(self):
        vdir = os.path.join(self.home, "verge")
        os.makedirs(os.path.join(vdir, "profiles"))
        with open(os.path.join(vdir, "profiles.yaml"), "w") as f:
            f.write("current: R1\nitems:\n- uid: R1\n  type: remote\n  url: %s\n" % FAKE_SUB)
        with open(os.path.join(vdir, "clash-verge.yaml"), "w") as f:
            f.write(textwrap.dedent("""\
                proxies:
                - name: some-node
                  type: vmess
                  server: %s
                  uuid: %s
                """ % (FAKE_HOST, FAKE_UUID)))
        # none of these lines matches a generic pattern, but each is a literal from the local config
        self.write("doc.md", "We tested against %s yesterday.\nThe panel lives at sub.leaky-airport.example.net.\n" % FAKE_HOST)
        r = self.scan(verge_dir=vdir)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("local-secret:node-server", r.stdout)
        self.assertIn("local-secret:subscription-host", r.stdout)  # secret-scan: allow
        self.assertNotIn(FAKE_HOST, r.stdout)

    def test_local_username_is_denied(self):
        self.write("x.md", "installed under scanner-test-user's account\n")
        r = self.scan()
        self.assertEqual(r.returncode, 1)
        self.assertIn("local-secret:local-username", r.stdout)

    def test_local_username_does_not_false_positive_on_longer_handle(self):
        self.write("x.md", "https://github.com/scanner-test-user99/made-in-heaven\n")
        r = self.scan()
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_git_history_is_scanned(self):
        subprocess.run(["git", "-C", self.repo, "init", "-q"], check=True)
        self.write("old.md", "token: abcdefghijklmnopqrstuvwxyz012345\n")  # secret-scan: allow
        subprocess.run(["git", "-C", self.repo, "add", "."], check=True)
        subprocess.run(["git", "-C", self.repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                        "commit", "-q", "-m", "leak"], check=True)
        self.write("old.md", "token: removed\n")                        # fixed in the working tree ...
        self.assertEqual(self.scan("--no-local").returncode, 0)
        r = self.scan("--no-local", "--history")                       # ... but still present in history
        self.assertEqual(r.returncode, 1)
        self.assertIn("<git history>", r.stdout)


if __name__ == "__main__":
    unittest.main()
