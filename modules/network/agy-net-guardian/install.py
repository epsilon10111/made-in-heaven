#!/usr/bin/env python3
"""Installer for agy-net-guardian (Antigravity-only egress guardian for mihomo-based proxy clients).

Default is a read-only PLAN. Nothing is modified unless you pass --apply.

What --apply does (each step is skipped with an explanation if its prerequisite is missing):
  1. detect the mihomo controller, Clash Verge Rev data dir and the running Antigravity install;
  2. add a managed block (proxy group + routing rules) to Clash Verge's GLOBAL Merge.yaml, so it survives
     subscription refreshes AND subscription switches (the group uses `include-all`, i.e. adapts to
     whatever nodes the active subscription provides);
  3. hot-apply the same group/rules to the generated runtime config and reload mihomo (no GUI click needed);
  4. install ~/.local/bin/agy-guardian + a systemd --user service (Linux);
  5. write the guardian's local config (kept on this machine only).
Every edited file is backed up first. --uninstall reverses all of it.

Never prints, copies or stores subscription URLs, node credentials or tokens.
Standard library only.
"""
import argparse
import datetime
import importlib.machinery
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GUARDIAN_SRC = os.path.join(HERE, "bin", "agy-guardian")
UNIT_TEMPLATE = os.path.join(HERE, "templates", "agy-guardian.service")

MARK_BEGIN = "# >>> made-in-heaven:agy-net-guardian (managed block - re-run install.py to update, --uninstall to remove) >>>"
MARK_END = "# <<< made-in-heaven:agy-net-guardian <<<"
HOT_TAG = "# made-in-heaven:agy-net"
QUIC_HOSTS = ["daily-cloudcode-pa.googleapis.com", "cloudcode-pa.googleapis.com", "aicode.googleapis.com"]
ROOT_RE = re.compile(r"(?i)^(.*?[/\\]antigravity(?:\.app|\.exe)?)(?=[/\\]|$)")


def load_guardian():
    loader = importlib.machinery.SourceFileLoader("agy_guardian", GUARDIAN_SRC)
    spec = importlib.util.spec_from_loader("agy_guardian", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


G = load_guardian()


# --------------------------------------------------------------------------- pure text helpers (unit-tested)
def escape_re(s):
    return re.sub(r"([.^$*+?()\[\]{}|\\])", r"\\\1", s)


def derive_roots(exe_paths):
    """Install roots of Antigravity (e.g. /opt/antigravity, /Applications/Antigravity.app) from exe paths."""
    roots = []
    for p in exe_paths:
        m = ROOT_RE.match(p)
        if m and "," not in m.group(1) and m.group(1) not in roots:
            roots.append(m.group(1))
    return roots


def parse_profiles(text):
    """Return (current_uid, {uid: {file,type,merge}}) from Clash Verge's profiles.yaml. Never reads URLs."""
    cur = re.search(r"^current:\s*(\S+)", text, re.M)
    items, uid = {}, None
    for line in text.splitlines():
        m = re.match(r"^- uid:\s*(\S+)", line)
        if m:
            uid = m.group(1)
            items[uid] = {}
            continue
        if uid:
            m = re.match(r"^\s+(file|type|merge):\s*(\S+)", line)
            if m and m.group(1) not in items[uid]:
                items[uid][m.group(1)] = m.group(2)
    return (cur.group(1) if cur else None), items


def group_spec(group, exclude_regex):
    # REJECT is the initial choice when mihomo has no saved selection or a selected node disappears.
    return {"name": group, "type": "select", "proxies": ["REJECT"], "include-all": True, "exclude-filter": exclude_regex}


def rules_for(group, roots):
    rules = ["AND,((PROCESS-NAME,language_server),(NETWORK,UDP),(DST-PORT,443),(DOMAIN,%s)),REJECT" % h
             for h in QUIC_HOSTS]                                   # force TCP: QUIC to these hosts is rejected
    # OAuth HTTPS uses the client's ordinary rules, even when the managed selector is paused.
    hosts = ",".join("(DOMAIN,%s)" % host for host in G.AUTH_HOSTS)
    auth = "AND,((NETWORK,TCP),(DST-PORT,443),(OR,(%s)))" % hosts
    processes = ["PROCESS-PATH-REGEX,(?i)^%s" % escape_re(root) for root in roots]
    for process in processes + ["PROCESS-NAME,language_server"]:
        rules.append("AND,((%s),(NOT,((%s)))),%s" % (process, auth, group))
    rules += ["DOMAIN,%s,%s" % (h, group) for h in QUIC_HOSTS]
    return rules


def jd(v):
    return json.dumps(v, ensure_ascii=False)


def render_block(group, exclude_regex, roots):
    spec = group_spec(group, exclude_regex)
    lines = [MARK_BEGIN, "prepend-proxy-groups:", "  - name: %s" % jd(spec["name"])]
    lines += ["    %s: %s" % (k, jd(v)) for k, v in spec.items() if k != "name"]
    lines.append("prepend-rules:")
    lines += ["  - %s" % jd(r) for r in rules_for(group, roots)]
    lines.append(MARK_END)
    return "\n".join(lines) + "\n"


BLOCK_RE = re.compile(r"(?:\n)?" + re.escape(MARK_BEGIN) + r".*?" + re.escape(MARK_END) + r"\n?", re.S)


def strip_block(text):
    return BLOCK_RE.sub("\n", text).rstrip("\n") + "\n" if BLOCK_RE.search(text) else text


def find_conflicts(text_without_block):
    return [k for k in ("prepend-rules", "prepend-proxy-groups")
            if re.search(r"^%s\s*:" % re.escape(k), text_without_block, re.M)]


def apply_block(text, block):
    base = strip_block(text)
    if base and not base.endswith("\n"):
        base += "\n"
    return base + "\n" + block


def hot_insert(runtime_text, group, exclude_regex, roots):
    """Insert the group + rules into a generated mihomo config (text-level, tagged for clean removal)."""
    text = hot_remove(runtime_text)
    lines = text.split("\n")

    def insert_after(key, new_items):
        for i, l in enumerate(lines):
            if re.match(r"^%s:\s*$" % re.escape(key), l):
                indent = ""
                for nxt in lines[i + 1:]:
                    m = re.match(r"^(\s*)-\s", nxt)
                    if m:
                        indent = m.group(1)
                        break
                    if nxt.strip() and not nxt.strip().startswith("#"):
                        break
                lines[i + 1:i + 1] = ["%s- %s  %s" % (indent, it, HOT_TAG) for it in new_items]
                return True
        return False

    spec = group_spec(group, exclude_regex)
    flow = "{" + ", ".join("%s: %s" % (k, jd(v)) for k, v in spec.items()) + "}"
    if not insert_after("proxy-groups", [flow]):
        raise ValueError("runtime config has no block-style 'proxy-groups:' list")
    if not insert_after("rules", [jd(r) for r in rules_for(group, roots)]):
        raise ValueError("runtime config has no block-style 'rules:' list")
    return "\n".join(lines)


def hot_remove(runtime_text):
    return "\n".join(l for l in runtime_text.split("\n") if HOT_TAG not in l)


def remove_materialized_prefix(text, merge_text):
    """Verge may regenerate the runtime, expanding the managed prefix and discarding its comments."""
    try:
        import yaml
    except ImportError:
        raise ValueError("upgrading a regenerated managed config requires PyYAML")
    match = BLOCK_RE.search(merge_text)
    if not match:
        raise ValueError("cannot identify the previous managed merge block")
    try:
        owned = yaml.safe_load(match.group())
        runtime = yaml.safe_load(text)
        sections = {k.value: v for k, v in yaml.compose(text).value}
    except yaml.YAMLError:
        raise ValueError("could not parse the managed configuration")
    lines = text.splitlines(keepends=True)
    edits = []
    expected = runtime.copy()
    for key in ("proxy-groups", "rules", "prepend-proxy-groups", "prepend-rules"):
        if key.startswith("prepend-") and key not in sections:
            continue
        prefix = owned[key if key.startswith("prepend-") else "prepend-" + key]
        seq = sections.get(key)
        entries = runtime.get(key)
        if not isinstance(entries, list) or not isinstance(seq, yaml.SequenceNode) or seq.flow_style:
            raise ValueError("unexpected runtime layout for %s" % key)
        indices = [i for i in range(len(entries)) if entries[i:i + len(prefix)] == prefix]
        if len(indices) != 1:
            raise ValueError("could not uniquely identify the managed entries in %s" % key)
        first = indices[0]
        after = first + len(prefix)
        start = seq.value[first].start_mark.line
        end = seq.value[after].start_mark.line if after < len(seq.value) else seq.end_mark.line
        if (not seq.start_mark.line <= start < end <= seq.end_mark.line or
                not re.match(r"^\s*-\s", lines[start])):
            raise ValueError("cannot safely edit aliased or inline runtime entries")
        # Remove the mirror key too when its entire value belonged to Verge's managed prefix.
        if key.startswith("prepend-") and len(prefix) == len(seq.value):
            start -= 1
            if start < 0 or lines[start].strip() != key + ":":
                raise ValueError("cannot safely remove the managed mirror")
            del expected[key]
        else:
            expected[key] = entries[:first] + entries[after:] or None
        edits.append((start, end))
    for start, end in sorted(edits, reverse=True):
        lines[start:end] = [line for line in lines[start:end] if not line.strip() or line.lstrip().startswith("#")]
    stripped = "".join(lines)
    if yaml.safe_load(stripped) != expected:
        raise ValueError("removing managed entries would change unrelated settings")
    return stripped


# --------------------------------------------------------------------------- environment detection
def running_exes():
    out = set()
    if os.path.isdir("/proc"):
        for pid in filter(str.isdigit, os.listdir("/proc")):
            try:
                out.add(os.readlink("/proc/%s/exe" % pid))
            except OSError:
                continue
    else:
        try:
            ps = subprocess.run(["ps", "-axo", "command="], capture_output=True, text=True).stdout
            for line in ps.splitlines():
                m = re.match(r"^(/.*?\.app/Contents/\S+|/\S+)", line.strip())
                if m:
                    out.add(m.group(1))
        except OSError:
            pass
    return out


def known_install_roots():
    h = os.path.expanduser("~")
    cands = [os.path.join(h, ".local", "opt", "antigravity"), "/opt/Antigravity", "/opt/antigravity",
             "/usr/share/antigravity", "/Applications/Antigravity.app",
             os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Antigravity")]
    return [c for c in cands if c and os.path.isdir(c)]


def verge_dir_candidates():
    h = os.path.expanduser("~")
    name = "io.github.clash-verge-rev.clash-verge-rev"
    return [os.path.join(h, ".local", "share", name), os.path.join(h, "Library", "Application Support", name),
            os.path.join(os.environ.get("APPDATA", ""), name)]


def unit_dir(a):
    return a.unit_dir or os.path.join(os.path.expanduser("~"), ".config", "systemd", "user")


def timestamp():
    return datetime.datetime.now().strftime("%Y%m%d-%H%M%S")


def backup(path):
    dst = "%s.mih-backup-%s" % (path, timestamp())
    shutil.copy2(path, dst)
    return dst


class Report:
    def __init__(self, apply):
        self.apply, self.problems = apply, []

    def say(self, tag, msg):
        print("%-8s %s" % ("[%s]" % tag, msg))

    def step(self, msg):
        self.say("apply" if self.apply else "plan", msg)


# --------------------------------------------------------------------------- install
def install(a):
    r = Report(a.apply)
    print("agy-net-guardian installer - %s\n" % ("APPLY" if a.apply else "PLAN (read-only; add --apply to make changes)"))
    cfg = G.load_config()
    if a.controller:
        cfg["controller"] = a.controller
    if a.secret:
        cfg["secret"] = a.secret

    # --- 1. detection
    api, note = G.detect_controller(cfg)
    if api:
        r.say("found", "mihomo controller: %s" % api.controller)
    else:
        r.say("MISSING", note)
        r.say("hint", "Start your proxy client (Clash Verge Rev / any mihomo-based client) with its external controller enabled, then re-run.")
        return 3

    exes = [p for p in running_exes() if re.search(r"(?i)antigravity", p)]
    roots = derive_roots(exes) or known_install_roots()
    if roots:
        r.say("found", "Antigravity install root(s): %s" % ", ".join(roots))
    else:
        r.say("warn", "no Antigravity install detected; routing will rely on process name 'language_server' + domain rules only")
    ls_log = cfg.get("language_server_log") or G.default_ls_log()
    r.say("found" if os.path.exists(ls_log) else "warn", "language_server log: %s%s" % (ls_log, "" if os.path.exists(ls_log) else " (not found yet; log feedback starts once Antigravity runs)"))

    vdir = a.verge_dir or next((d for d in verge_dir_candidates() if os.path.isdir(d)), None)
    runtime_path = os.path.join(vdir, "clash-verge.yaml") if vdir else None
    merge_path = a.merge_file
    if not merge_path and vdir and os.path.exists(os.path.join(vdir, "profiles.yaml")):
        with open(os.path.join(vdir, "profiles.yaml"), encoding="utf8") as f:
            cur, items = parse_profiles(f.read())
        if a.profile_merge:
            uid = (items.get(cur) or {}).get("merge")
            fname = (items.get(uid) or {}).get("file") if uid else None
        else:
            fname = (items.get("Merge") or {}).get("file") or "Merge.yaml"
        if fname:
            merge_path = os.path.join(vdir, "profiles", fname)
    if vdir:
        r.say("found", "Clash Verge Rev data dir: %s" % vdir)
        r.say("found" if merge_path and os.path.exists(merge_path) else "warn", "merge file to edit (%s): %s" % (
            "current profile's" if a.profile_merge else "GLOBAL, applies to every subscription", merge_path))
    else:
        r.say("warn", "Clash Verge Rev data dir not found - the persistent config edit and hot-apply are skipped; the block is printed below to paste into your client")

    group = a.group
    grp = api.request("GET", "/proxies/" + G.q(group))[0] == 200
    merge_text = ""
    if merge_path and os.path.exists(merge_path):
        with open(merge_path, encoding="utf8") as f:
            merge_text = f.read()
    runtime_text = ""
    if runtime_path and os.path.exists(runtime_path):
        with open(runtime_path, encoding="utf8") as f:
            runtime_text = f.read()
    ours = MARK_BEGIN in merge_text or HOT_TAG in runtime_text
    if grp and not ours:
        r.say("CONFLICT", "a proxy group named %r already exists and was not created by this installer." % group)
        r.say("hint", "Re-run with --group <other-name>, or rename/remove your existing group first. Nothing was changed.")
        return 2

    exclude = G.DEFAULTS["ignore_nodes_regex"]
    block = render_block(group, exclude, roots)
    if not merge_path or not vdir:
        print("\n--- paste into your client's merge/override (mihomo syntax; for a plain config rename the keys to proxy-groups / rules) ---")
        print(block)
        print("--- end ---\n")

    # --- 2. persistent edit
    new_merge = None
    if merge_path and vdir:
        base = strip_block(merge_text)
        conflicts = find_conflicts(base)
        if conflicts:
            r.say("CONFLICT", "%s already defines top-level %s. Merge the lists by hand (YAML cannot have the key twice)." % (
                merge_path, " and ".join(conflicts)))
            print("\n--- add these items to your existing lists ---")
            print(block)
            print("--- end ---")
            return 2
        new_merge = apply_block(merge_text, block)
        r.step("%s managed block in %s (backup first)" % ("update" if MARK_BEGIN in merge_text else "append", merge_path))

    # --- 3. hot apply
    do_hot = bool(runtime_text) and not a.no_hot_apply and vdir is not None
    new_runtime = None
    if do_hot:
        try:
            base_runtime = runtime_text
            if grp and MARK_BEGIN in merge_text and HOT_TAG not in runtime_text:
                base_runtime = remove_materialized_prefix(runtime_text, merge_text)
            new_runtime = hot_insert(base_runtime, group, exclude, roots)
            r.step("hot-apply group + rules to %s and reload mihomo (backup first; validated with `mihomo -t` when available)" % runtime_path)
        except ValueError as e:
            r.say("CONFLICT", "hot-apply stopped: %s" % e)
            return 2
    elif vdir:
        r.say("note", "hot-apply disabled: in Clash Verge click the profile once (re-apply) so the merge block takes effect")

    # --- 4. guardian + service
    bin_dir = a.bin_dir or os.path.join(os.path.expanduser("~"), ".local", "bin")
    bin_dst = os.path.join(bin_dir, "agy-guardian")
    r.step("install %s" % bin_dst)
    cdir, _ = G.app_dirs()
    conf_path = os.path.join(cdir, "config.json")
    r.step("write guardian config %s (local only, chmod 600)" % conf_path)
    use_service = sys.platform.startswith("linux") and not a.no_service and shutil.which("systemctl")
    unit_path = os.path.join(unit_dir(a), "agy-guardian.service")
    if use_service:
        r.step("install + enable systemd user service %s" % unit_path)
    else:
        r.say("note", "no service installed (non-Linux or --no-service). Run `%s run` at login yourself; see GUIDE.md for launchd / Task Scheduler recipes." % bin_dst)

    if not a.apply:
        print("\nNothing was changed. Re-run with --apply to execute the steps above.")
        return 0

    # ---- execute
    merge_backup = None
    if new_merge is not None:
        if os.path.exists(merge_path):
            merge_backup = backup(merge_path)
            r.say("backup", merge_backup)
        os.makedirs(os.path.dirname(merge_path), exist_ok=True)
        with open(merge_path, "w", encoding="utf8") as f:
            f.write(new_merge)
        r.say("done", "merge block written")

    if do_hot:
        ok = hot_apply(api, runtime_path, runtime_text, new_runtime, vdir, r)
        if ok:
            code, live = api.request("GET", "/proxies/" + G.q(group))
            if code != 200 or live.get("type") != "Selector" or "REJECT" not in live.get("all", []):
                r.say("FAILED", "managed selector was not activated; restoring previous configuration")
                with open(runtime_path, "w", encoding="utf8") as f:
                    f.write(runtime_text)
                api.request("PUT", "/configs?force=true", {"path": runtime_path}, timeout=30)
                ok = False
        if not ok:
            if merge_backup:
                shutil.copy2(merge_backup, merge_path)
            elif new_merge is not None:
                os.remove(merge_path)
            return 4
        r.say("done", "group %r is live in mihomo" % group)

    os.makedirs(bin_dir, exist_ok=True)
    shutil.copyfile(GUARDIAN_SRC, bin_dst)
    os.chmod(bin_dst, 0o755)
    r.say("done", "installed %s" % bin_dst)

    conf = {}
    if os.path.exists(conf_path):
        try:
            with open(conf_path, encoding="utf8") as f:
                conf = json.load(f)
        except ValueError:
            conf = {}
    original_conf = conf.copy() if os.path.exists(conf_path) else None
    conf["group"] = group
    conf.setdefault("process_match", ["antigravity"])
    if a.controller or conf.get("controller"):
        conf["controller"] = api.controller
    if a.secret:
        conf["secret"] = a.secret
    if runtime_path:
        conf["runtime_config"] = runtime_path
    os.makedirs(cdir, exist_ok=True)
    if conf != original_conf:
        with open(conf_path, "w", encoding="utf8") as f:
            json.dump(conf, f, ensure_ascii=False, indent=2)
    os.chmod(conf_path, 0o600)
    r.say("done", "guardian config written")

    if use_service:
        with open(UNIT_TEMPLATE, encoding="utf8") as f:
            unit = f.read().replace("{{PYTHON}}", sys.executable).replace("{{BIN}}", bin_dst)
        os.makedirs(os.path.dirname(unit_path), exist_ok=True)
        with open(unit_path, "w", encoding="utf8") as f:
            f.write(unit)
        for cmd in (["systemctl", "--user", "daemon-reload"], ["systemctl", "--user", "enable", "agy-guardian.service"],
                    ["systemctl", "--user", "restart", "agy-guardian.service"]):
            res = subprocess.run(cmd, capture_output=True, text=True)
            if res.returncode:
                r.say("FAILED", "%s: %s" % (" ".join(cmd), res.stderr.strip()))
                return 4
        r.say("done", "service enabled and started (journalctl --user -u agy-guardian -n 20 --no-pager -o cat)")
    print("\nNext: python3 %s status   (after ~15 s)   and start a NEW Antigravity session." % bin_dst)
    return 0


def hot_apply(api, runtime_path, old_text, new_text, vdir, r):
    mih = G.find_mihomo_bin()
    tmp = os.path.join(vdir, ".mih-validate.yaml")
    try:
        with open(tmp, "w", encoding="utf8") as f:
            f.write(new_text)
        if mih:
            res = subprocess.run([mih, "-t", "-d", vdir, "-f", tmp], capture_output=True, text=True)
            if res.returncode != 0:
                r.say("FAILED", "mihomo rejected the new config (exit %s)" % res.returncode)
                return False
            r.say("done", "config validated by mihomo -t")
        else:
            r.say("warn", "no mihomo binary found for validation; relying on the reload result")
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    r.say("backup", backup(runtime_path))
    with open(runtime_path, "w", encoding="utf8") as f:
        f.write(new_text)
    code, body = api.request("PUT", "/configs?force=true", {"path": runtime_path}, timeout=30)
    if code not in (200, 204):
        with open(runtime_path, "w", encoding="utf8") as f:
            f.write(old_text)
        api.request("PUT", "/configs?force=true", {"path": runtime_path}, timeout=30)
        r.say("FAILED", "reload returned HTTP %s; original config restored" % code)
        return False
    r.say("done", "mihomo reloaded")
    return True


# --------------------------------------------------------------------------- uninstall
def uninstall(a):
    r = Report(a.apply)
    print("agy-net-guardian uninstall - %s\n" % ("APPLY" if a.apply else "PLAN (read-only; add --apply)"))
    cfg = G.load_config()
    if a.controller:
        cfg["controller"] = a.controller
    api, _ = G.detect_controller(cfg)
    vdir = a.verge_dir or next((d for d in verge_dir_candidates() if os.path.isdir(d)), None)
    runtime_path = os.path.join(vdir, "clash-verge.yaml") if vdir else None
    merge_paths = [a.merge_file] if a.merge_file else (
        [os.path.join(vdir, "profiles", f) for f in os.listdir(os.path.join(vdir, "profiles"))
         if f.endswith(".yaml")] if vdir and os.path.isdir(os.path.join(vdir, "profiles")) else [])
    targets = []
    for p in merge_paths:
        try:
            with open(p, encoding="utf8") as f:
                if MARK_BEGIN in f.read():
                    targets.append(p)
        except OSError:
            pass
    for p in targets:
        r.step("remove managed block from %s (backup first)" % p)
    hot = False
    if runtime_path and os.path.exists(runtime_path):
        with open(runtime_path, encoding="utf8") as f:
            hot = HOT_TAG in f.read()
    if hot and api:
        r.step("remove hot-applied lines from %s and reload mihomo" % runtime_path)
    unit = os.path.join(unit_dir(a), "agy-guardian.service")
    use_service = not a.no_service and bool(shutil.which("systemctl"))
    bin_dst = os.path.join(a.bin_dir or os.path.join(os.path.expanduser("~"), ".local", "bin"), "agy-guardian")
    if os.path.exists(unit):
        if use_service:
            r.step("stop, disable and remove %s" % unit)
        else:
            r.say("note", "%s left untouched (--no-service)" % unit)
    if os.path.exists(bin_dst):
        r.step("remove %s" % bin_dst)
    cdir, sdir = G.app_dirs()
    if a.purge:
        r.step("delete guardian config/state: %s , %s" % (cdir, sdir))
    if not a.apply:
        print("\nNothing was changed. Re-run with --apply.")
        return 0
    if os.path.exists(unit) and use_service:
        subprocess.run(["systemctl", "--user", "disable", "--now", "agy-guardian.service"], capture_output=True)
        os.remove(unit)
        subprocess.run(["systemctl", "--user", "daemon-reload"], capture_output=True)
        r.say("done", "service removed")
    if api:
        api.request("DELETE", "/proxies/" + G.q(a.group))
    for p in targets:
        r.say("backup", backup(p))
        with open(p, encoding="utf8") as f:
            t = f.read()
        with open(p, "w", encoding="utf8") as f:
            f.write(strip_block(t))
        r.say("done", "block removed from %s" % p)
    if hot and api:
        with open(runtime_path, encoding="utf8") as f:
            old = f.read()
        r.say("backup", backup(runtime_path))
        with open(runtime_path, "w", encoding="utf8") as f:
            f.write(hot_remove(old))
        code, _ = api.request("PUT", "/configs?force=true", {"path": runtime_path}, timeout=30)
        r.say("done" if code in (200, 204) else "FAILED", "mihomo reload HTTP %s" % code)
    if os.path.exists(bin_dst):
        os.remove(bin_dst)
        r.say("done", "removed %s" % bin_dst)
    if a.purge:
        shutil.rmtree(cdir, ignore_errors=True)
        shutil.rmtree(sdir, ignore_errors=True)
        r.say("done", "config/state deleted")
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--apply", action="store_true", help="actually make changes (default: read-only plan)")
    p.add_argument("--uninstall", action="store_true")
    p.add_argument("--purge", action="store_true", help="with --uninstall: also delete guardian config and state")
    p.add_argument("--group", default="Antigravity", help="name of the proxy group to create (default: Antigravity)")
    p.add_argument("--controller", help="mihomo controller, e.g. unix:/tmp/verge/verge-mihomo.sock or http://127.0.0.1:9097")
    p.add_argument("--secret", help="controller secret, if your client set one (stored only in the local guardian config)")
    p.add_argument("--verge-dir", help="Clash Verge Rev data dir (auto-detected)")
    p.add_argument("--merge-file", help="edit this merge file instead of the auto-detected one")
    p.add_argument("--profile-merge", action="store_true",
                   help="use the CURRENT profile's merge file instead of the global Merge.yaml (not recommended: lost when you switch subscription)")
    p.add_argument("--no-hot-apply", action="store_true")
    p.add_argument("--no-service", action="store_true", help="never install, start, stop or remove the systemd service")
    p.add_argument("--bin-dir", help="where to install agy-guardian (default ~/.local/bin)")
    p.add_argument("--unit-dir", help="where the systemd unit lives (default ~/.config/systemd/user)")
    a = p.parse_args()
    sys.exit(uninstall(a) if a.uninstall else install(a))


if __name__ == "__main__":
    main()
