#!/usr/bin/env python3
"""check-no-secrets: refuse to publish proxy credentials, subscription links or personal paths.

Run it before every commit / push of this repository:

    python3 tools/check-no-secrets.py                 # scan the working tree
    python3 tools/check-no-secrets.py --history       # also scan every commit in git history

Three layers:
  1. generic patterns   - proxy URIs (vmess://, hysteria2://, ...), subscription URLs carrying tokens,
                          UUIDs, `secret/password/token = <long value>`, personal home-directory paths;
  2. local deny-list    - values read from THIS machine's proxy client (node servers, uuids, passwords,
                          subscription URLs, your username/hostname) are searched for literally, so a leak
                          is caught even when it matches no generic pattern;
  3. masked reporting   - findings show file:line and a masked hint, never the secret itself.

Exit status 0 = clean, 1 = findings. Add `secret-scan: allow` on a line to whitelist a deliberate fake.
Standard library only.
"""
import argparse
import getpass
import os
import re
import socket
import subprocess
import sys
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_ROOT = os.path.dirname(HERE)

PATTERNS = [
    ("proxy-uri", re.compile(r"\b(?:vmess|vless|trojan|ssr?|hysteria2?|hy2|tuic|anytls|wireguard)://[^\s\"'<>`)\]]{8,}", re.I)),
    ("subscription-url", re.compile(r"https?://[^\s\"'<>`]+[?&](?:token|flag|sub|key|password|passwd|uuid|auth)=[^\s\"'<>`&]{6,}", re.I)),
    ("uuid", re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)),
    ("secret-assignment", re.compile(
        r"""(?i)\b(?:secret|password|passwd|token|api[_-]?key|private[_-]?key|auth[_-]?str)\b["']?\s*[:=]\s*["']?[A-Za-z0-9+/=_\-]{16,}""")),
    ("home-path", re.compile(r"(?:/home/|/Users/|[A-Za-z]:\\Users\\)([A-Za-z0-9._-]+)")),
]
GENERIC_HOME_NAMES = {"u", "user", "you", "me", "name", "username", "yourname", "example", "alice", "bob", "runner", "someone", "shared", "public"}
ALLOW_MARK = "secret-scan: allow"
PLACEHOLDER_HINTS = ("example.invalid", "example.com", "FAKE", "REDACTED", "xxxx", "your-", "<your")
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv"}
MAX_BYTES = 2_000_000

DENY_KEYS = re.compile(
    r"""(?:^|[\s{,])(server|uuid|password|auth-str|auth|obfs-password|private-key|public-key|short-id|sni|servername|host|Host)\s*:\s*["']?([^\s"',}#]+)""")
IGNORED_VALUES = {"auto", "true", "false", "none", "null", "localhost", "127.0.0.1", "0.0.0.0", "www.google.com",
                  "www.googleapis.com", "daily-cloudcode-pa.googleapis.com", "aicode.googleapis.com", "cloudcode-pa.googleapis.com",
                  "www.gstatic.com", "gstatic.com", "play.googleapis.com"}


def mask(v):
    return "%s…(%d chars)" % (v[:2], len(v))


def verge_dirs():
    h = os.path.expanduser("~")
    n = "io.github.clash-verge-rev.clash-verge-rev"
    return [d for d in (os.path.join(h, ".local", "share", n), os.path.join(h, "Library", "Application Support", n),
                        os.path.join(os.environ.get("APPDATA", ""), n)) if d and os.path.isdir(d)]


def local_denylist(extra_dirs):
    """Literal strings from this machine that must never appear in the repository. Returns {value: kind}."""
    deny = {}

    def add(v, kind, minlen=6):
        v = (v or "").strip().strip("'\"")
        if len(v) >= minlen and v.lower() not in IGNORED_VALUES:
            deny[v] = kind

    try:
        add(getpass.getuser(), "local-username", 3)
    except Exception:  # noqa: BLE001
        pass
    add(socket.gethostname().split(".")[0], "local-hostname", 4)
    for d in list(extra_dirs) + verge_dirs():
        pf = os.path.join(d, "profiles.yaml")
        if os.path.exists(pf):
            for line in open(pf, encoding="utf8", errors="ignore"):
                m = re.match(r"^\s+url:\s*(\S+)", line)
                if m:
                    u = m.group(1).strip("'\"")
                    add(u, "subscription-url", 12)
                    p = urlparse(u)
                    add(p.hostname, "subscription-host", 6)
                    for tok in re.split(r"[/?&=]", (p.path or "") + "?" + (p.query or "")):
                        add(tok, "subscription-token", 16)
        files = [os.path.join(d, "clash-verge.yaml")]
        pdir = os.path.join(d, "profiles")
        if os.path.isdir(pdir):
            files += [os.path.join(pdir, f) for f in os.listdir(pdir) if f.endswith((".yaml", ".yml")) and os.path.getsize(os.path.join(pdir, f)) > 2000]
        for fp in files:
            if not os.path.exists(fp) or os.path.getsize(fp) > 20_000_000:
                continue
            for line in open(fp, encoding="utf8", errors="ignore"):
                for key, val in DENY_KEYS.findall(line):
                    if key.lower() in ("sni", "servername", "host") and len(val) < 24:
                        continue                                 # generic SNI/Host values are not worth denying
                    add(val, "node-" + key.lower())
    return deny


def candidate_files(root):
    try:
        out = subprocess.run(["git", "-C", root, "ls-files", "-co", "--exclude-standard", "-z"],
                             capture_output=True, check=True).stdout.decode("utf8", "ignore")
        return [os.path.join(root, p) for p in out.split("\0") if p]
    except (OSError, subprocess.CalledProcessError):
        found = []
        for dp, dn, fn in os.walk(root):
            dn[:] = [d for d in dn if d not in SKIP_DIRS]
            found += [os.path.join(dp, f) for f in fn]
        return found


def scan_text(label, text, deny, findings):
    for i, line in enumerate(text.splitlines(), 1):
        if ALLOW_MARK in line:
            continue
        for name, rx in PATTERNS:
            for m in rx.finditer(line):
                hit = m.group(0)
                if any(h in hit for h in PLACEHOLDER_HINTS):
                    continue
                if name == "home-path" and m.group(1).lower() in GENERIC_HOME_NAMES:
                    continue
                findings.append((label, i, name, mask(hit)))
        low = line.lower()
        for val, kind in deny.items():
            if kind in ("local-username", "local-hostname"):
                if re.search(r"(?<![A-Za-z0-9_-])" + re.escape(val) + r"(?![A-Za-z0-9_-])", line, re.I):
                    findings.append((label, i, "local-secret:" + kind, mask(val)))
            elif val.lower() in low:
                findings.append((label, i, "local-secret:" + kind, mask(val)))


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--root", default=DEFAULT_ROOT, help="repository root (default: this repo)")
    p.add_argument("--history", action="store_true", help="also scan the full git history")
    p.add_argument("--no-local", action="store_true", help="skip the local deny-list (generic patterns only)")
    p.add_argument("--verge-dir", action="append", default=[], help="extra Clash Verge data dir(s) to build the deny-list from")
    a = p.parse_args()

    deny = {} if a.no_local else local_denylist(a.verge_dir)
    findings = []
    n = 0
    for fp in candidate_files(a.root):
        try:
            if os.path.getsize(fp) > MAX_BYTES:
                continue
            data = open(fp, "rb").read()
        except OSError:
            continue
        if b"\0" in data:
            continue
        n += 1
        scan_text(os.path.relpath(fp, a.root), data.decode("utf8", "ignore"), deny, findings)
    if a.history:
        try:
            log = subprocess.run(["git", "-C", a.root, "log", "-p", "--all", "--no-color"], capture_output=True, text=True).stdout
            scan_text("<git history>", log, deny, findings)
        except OSError:
            pass
    print("scanned %d file(s)%s; local deny-list: %d value(s)" % (n, " + git history" if a.history else "", len(deny)))
    if findings:
        print("\nFOUND %d potential leak(s):" % len(findings))
        for label, line, kind, hint in findings:
            print("  %s:%d  [%s]  %s" % (label, line, kind, hint))
        print("\nFix them (use placeholders), or add `secret-scan: allow` to a line that is a deliberate fake.")
        return 1
    print("clean: no proxy credentials, subscription links or personal paths found.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
