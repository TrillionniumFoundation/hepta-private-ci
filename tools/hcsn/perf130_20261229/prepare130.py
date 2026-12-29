"""Generate an isolated source overlay. No installation or network actions."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

from history import HERE, HELPER, PINS, PREFIX, check, copy_core, raw


def sha(file):
    with file.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def write(path, value):
    with path.open("xb") as f:
        f.write((json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode())
        f.flush()
        os.fsync(f.fileno())


def helper(root=None, source=None):
    before = raw(root, HELPER) if source is None else source
    check(hashlib.sha256(before).hexdigest() == PINS["sha256"][HELPER], "helper source")
    line = b"    let memory = empty(&MEMORY, /*memory*/ true).await;"
    check(before.count(line) == 1, "helper anchor")
    extra = b"""    #[cfg(target_os = "linux")]
    if let Some(images) = reg130::receive() {
        return CURRENT.scope(images, work).await;
    }
"""
    return before.replace(line, extra + line) + (HERE / "batch130.rs").read_bytes()


def relay(root):
    source = raw(root, PREFIX + "reg96_relay.py").decode()
    for a, b in [
        ('lab=base/("template92Build/signedcheck" if cfg["variant"] else "blank41Check/signedcheck")',
         'lab=base/"trial130Build"/"signedcheck"'),
        ('"reg72_peer.py"', '"peer130.py"'),
        ('exe if role=="actor" else "none"]',
         'exe if role=="actor" else "none","RT"[cfg["variant"]],cfg["pin"]]'),
        ('marks=[],status={},complete=False)', 'marks=[],status={},complete=False,pin=cfg["pin"])'),
        ('ix in range(9) and type(cfg["images"]) is bool',
         'ix in (6,8) and cfg["images"] is True and re.fullmatch("[a-f0-9]{64}",cfg["pin"])'),
    ]:
        check(source.count(a) == 1, "relay anchor")
        source = source.replace(a, b)
    # Invoke only through the journaled controller.
    return source.split('if __name__=="__main__":')[0].encode()


def stage(root, dest):
    dest.mkdir()
    work = dest / "package"
    work.mkdir()
    copy_core(root, work)
    patched = dest / HELPER
    patched.parent.mkdir(parents=True)
    patched.write_bytes(helper(root))
    (work / "relay130.py").write_bytes(relay(root))
    for code in ("history.py", "pins.json", "transport130.py", "peer130.py",
                 "prepare130.py", "controller130.py", "review130.py", "batch130.rs"):
        (work / code).write_bytes((HERE / code).read_bytes())
    for name in ("reg96_tickcheck.py", "reg119_suite.json"):
        (work / name).write_bytes(raw(root, PREFIX + name))
    return sha(patched)


def scripts():
    return {p.name: sha(p) for p in sorted(HERE.iterdir())
            if p.suffix in (".py", ".rs", ".json") and p.name != "pin130.json"}


def sid(entries):
    data = json.dumps(sorted(entries), separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def lock(tree, target, binary, xml, log, profile):
    """Run only on the isolated, built tree. The profile file must be sanitized."""
    from transport130 import EMIT
    check(target.name == "signedcheck", "profile")
    check(re.fullmatch(r"codex_hepta_agentd-[a-f0-9]{16}", binary), "program")
    base = subprocess.check_output(["git", "show", PINS["commit"] + ":" + HELPER], cwd=tree)
    check(sha(tree / HELPER) == hashlib.sha256(helper(source=base)).hexdigest(),
          "overlay not applied or different")
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tree, text=True).strip()
    check(git("status", "--porcelain", "--", "codex-rs") == "", "unclean Rust tree")
    revision = git("rev-parse", "HEAD:codex-rs")
    check(git("diff", "--name-only", PINS["commit"], "HEAD", "--", "codex-rs") == HELPER,
          "test-only overlay required")
    old = json.loads((HERE / "reg119_suite.json").read_bytes())
    check(sha(HERE / "reg119_suite.json") == PINS["sha256"][PREFIX + "reg119_suite.json"],
          "past suite")
    new = ("codex-hepta-agentd", EMIT)
    cases = list(ET.fromstring(xml.read_bytes()).iter("testcase"))
    tested = {(e.attrib["classname"], e.attrib["name"]) for e in cases}
    check(len(tested) == len(cases) == 479 and new in tested, "expected Linux cases")
    check(all(e.find(k) is None for e in cases for k in ("error", "failure", "skipped")),
          "test failures")
    check(sid(tested - {new}) == old["cases"], "changed previous cases")
    text = log.read_text()
    rows = re.findall(r"^ *PASS +\[ *[0-9.]+s\] +\( *([0-9]+)/479\) +(\S+) +(\S+) *$", text, re.M)
    check(len(rows) == 479 and {(k, t) for _, k, t in rows} == tested
          and {int(i) for i, _, _ in rows} == set(range(1, 480)), "log/JUnit mismatch")
    [line] = [s.strip() for s in text.splitlines() if s.strip().startswith("Summary [")]
    check(re.search(r"479 tests run: 479 passed(?: \([1-9][0-9]* slow\))?, 13 skipped$", line),
          "unexpected run or skips")
    check(not re.search(r"^ *(?:FAIL|TRY [0-9]+|RETRY) ", text, re.M), "retry")
    inventory = {}
    skipped = []
    for label in sorted({k for k, _ in tested}):
        stem = label.split("::")[-1].replace("-", "_")
        check(re.fullmatch("[a-z_0-9]+", stem), "test name")
        expected = {n for k, n in tested if k == label}
        good = []
        for path in sorted((target / "deps").glob(stem + "-????????????????")):
            check(re.fullmatch(stem + "-[a-f0-9]{16}", path.name), "libtest binary")
            if label == new[0] and path.name != binary:
                continue
            exe = target / "codex-hepta-agentd"
            if exe.is_file() and (path.samefile(exe) or sha(path) == sha(exe)):
                continue
            def names(*flags):
                args = [path, "--list", "--format", "terse", *flags]
                lines = subprocess.check_output(args, text=True, timeout=30).splitlines()
                check(len(lines) == len(set(lines)) and all(x.endswith(": test") for x in lines),
                      "libtest listing")
                return {x[:-6] for x in lines}
            all_cases = names()
            ignored = names("--ignored")
            if all_cases == expected | ignored and ignored.isdisjoint(expected):
                good.append((path, ignored))
        [(path, ignored)] = good
        inventory[label] = [path.name, sha(path)]
        skipped.extend([label, x] for x in sorted(ignored))
    check(len(inventory) == 25 and skipped == old["ignored"], "inventory")
    record = dict(revision=revision, previous_tree=PINS["base_tree"], program=binary,
                  helper=sha(tree / HELPER), profile=sha(profile), cli=sha(target / "codex"),
                  unit=sha(target / "deps" / binary), scripts=scripts(), cases=sid(tested),
                  junit=sha(xml), log=sha(log), inventory=inventory)
    write(HERE / "pin130.json", record)
    return sha(HERE / "pin130.json")


def verify_installation(role, program, expected):
    pin = HERE / "pin130.json"
    check(sha(pin) == expected, "installation digest")
    record = json.loads(pin.read_bytes())
    check(record["scripts"] == scripts(), "protocol drift")
    if role == "actor":
        cli = Path(os.environ["HEPTA_COGNITIVE_TEST_CODEX_EXE"])
        unit = Path(program)
        check(cli.name == "codex" and unit == cli.parent / "deps" / record["program"], "same build")
        check(sha(cli) == record["cli"] and sha(unit) == record["unit"], "binary drift")
    return record


if __name__ == "__main__":
    if sys.argv[1] == "stage":
        print(stage(Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve()))
    elif sys.argv[1] == "lock":
        tree, target, binary, xml, log, profile = sys.argv[2:]
        print(lock(Path(tree).resolve(), Path(target).resolve(), binary,
                   Path(xml), Path(log), Path(profile)))
    else:
        raise SystemExit("stage or lock")
