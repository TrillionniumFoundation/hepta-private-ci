"""Build a new isolated pair from the two read-only ABBA checkouts."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess

D = Path.cwd()
PREVIOUS = D.parent / "archive"
CELL = Path("trillionnium/crates/trnm-data-availability/src/cell")
FILES = ("archive.rs", "archive_tests.rs", "retention.rs")


def need(value, why):
    if not value:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def output(src, *args):
    return subprocess.check_output(args, cwd=src).decode()


def gate(src, action="--dev"):
    result = json.loads(output(src, "bash", "scripts/project-preflight.sh", action))
    need(result["result"] == "PASS", "gate")
    return result["result"]


def inventory(src):
    entries = {}
    for line in output(src, "git", "ls-files", "-s", "-z").split("\0"):
        if not line:
            continue
        prefix, name = line.split("\t", 1)
        if name.startswith("evidence/"):
            continue
        mode, digest, stage = prefix.split()
        need(mode in ("100644", "100755") and stage == "0", "mode")
        entries[name] = (mode, digest)
    need(len(entries) == 5692, "entries")
    return entries


def check_free():
    n = shutil.disk_usage(D).free
    need(n > 28 * 2**30, "space")
    return n


os.umask(0o077)
os.environ.update(GIT_OPTIONAL_LOCKS="0", GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1", RUSTUP_TOOLCHAIN="1.95.0")
need(sha((D / "records/plan.json").read_bytes()) == "c1f4d94c425d7f4ef8d90609a036ace1fbb481666a76c951e78a98ffee597f0e", "plan")
need(sha((D / "run_probe.py").read_bytes()) == "e20419fe083287a6eae764e152af0d4ce9167334cad76ec68865438322b835cd", "runner")
plan = json.loads((D / "records/plan.json").read_text())
print("started", check_free(), flush=True)
(D / "tmp").mkdir()
os.environ["TMPDIR"] = str(D / "tmp")
index = {}
for arm in plan["order"]:
    origin = PREVIOUS / arm
    gate(origin)
    index[arm] = inventory(origin)
    target = D / arm
    target.mkdir()
    shutil.copytree(origin / ".git", target / ".git")
    need((origin / ".git/index").stat().st_ino != (target / ".git/index").stat().st_ino, "independent index")
    need(output(target, "git", "write-tree", "--missing-ok").strip() == plan["baselines"]["AB".index(arm)], "parent")
changed = {name for name in index["A"] if index["A"][name] != index["B"][name]}
need(changed == {str(CELL / f) for f in FILES[:2]}, "parent delta")
for i, name in enumerate(index["A"], 1):
    if i % 1000 == 0:
        print("independent copies", i, check_free(), flush=True)
    for arm in "AB":
        prev, target = PREVIOUS / arm / name, D / arm / name
        mode, expected = index[arm][name]
        need(not prev.is_symlink() and target.resolve().is_relative_to(D / arm), "path")
        if arm == "A" or name in changed:
            data = prev.read_bytes()
        need(blob(data) == expected, "base content " + name)
        target.parent.mkdir(exist_ok=True, parents=True)
        with target.open("xb") as out:
            out.write(data)
        if mode == "100755":
            target.chmod(0o700)
        need(blob(target.read_bytes()) == expected and bool(target.stat().st_mode & 0o111) == (mode == "100755"), "write")
info = {}
for i, tag in enumerate("AB"):
    src = D / tag
    patch = D / f"trace96-{tag}.patch"
    need(sha(patch.read_bytes()) == plan["patch_sha256"][i], "patch")
    preflight = gate(src)
    output(src, "git", "apply", "--check", patch)
    output(src, "git", "apply", patch)
    output(src, "git", "add", "--", *(CELL / f for f in FILES))
    staged = gate(src, "--staged")
    tree = output(src, "git", "write-tree", "--missing-ok").strip()
    need(tree == plan["traces"][i], "trace tree")
    text = (src / CELL / "archive_tests.rs").read_text()
    case = text.split("fn " + plan["argv_after_exe"][0].split("::")[-1] + "()", 1)[1].split("\n#[test]", 1)[0]
    need("started + Duration::from_millis(100)" in case and "elapsed < Duration::from_millis(600)" in case, "limits")
    info[tag] = dict(tree=tree, blobs=[blob((src / CELL / f).read_bytes()) for f in FILES],
                     case_sha256=sha(case.encode()), lock=sha((src / "trillionnium/Cargo.lock").read_bytes()), files=5692,
                     preflight=preflight, staged=staged, rustc=output(src, "rustc", "-V").strip(),
                     cargo=output(src, "cargo", "-V").strip(), free_after_copy=check_free())
    print(tag, info[tag], flush=True)
with (D / "records/trees.json").open("x") as out:
    json.dump(info, out, indent=2, sort_keys=True)
    out.write("\n")
for name in ("cache", "index"):
    shutil.copytree(PREVIOUS / "cargo/registry" / name, D / "cargo/registry" / name)
print("Launching pair", check_free(), flush=True)
os.execv("/usr/bin/python3", ["/usr/bin/python3", "-IB", "run_probe.py"])
