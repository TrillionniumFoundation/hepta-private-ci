"""Repeat a named branch snapshot without following later changes."""

from collections import Counter
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import shutil
import subprocess
import sys
import audit
from across import ROOT, BASE, git
from refresh import snapshot, fingerprint
from snapshot_current import dump, EXPECTED

PREVIOUS = "918ad4a2ba1077d6bc90c16304ecc83d4fee0ef9"
NEW = "e97eadd75d6da5222614c97b18b021cb025544c8"


def fill(commit):
    objs = sorted(
        {
            ln.split(b"\t")[0].split()[2]
            for ln in git("ls-tree", "-rz", commit).split(b"\0")[:-1]
        }
    )
    status = git(
        "--no-lazy-fetch",
        "cat-file",
        "--batch-check=%(objectname) %(objecttype)",
        input=b"\n".join(objs) + b"\n",
    ).splitlines()
    assert len(status) == len(objs)
    missing = [s.split()[0] for s in status if s.endswith(b" missing")]
    print("Main blobs", len(objs), "absent", len(missing), flush=True)
    for i in range(0, len(missing), 1000):
        git(
            "-c",
            "fetch.negotiationAlgorithm=noop",
            "-c",
            "fetch.unpackLimit=1",
            "fetch",
            "--no-tags",
            "--no-recurse-submodules",
            "--no-write-fetch-head",
            "--filter=blob:none",
            "origin",
            "--stdin",
            input=b"\n".join(missing[i : i + 1000]) + b"\n",
        )


def run(oldref, newref, out):
    old = snapshot(oldref)
    fresh = snapshot(newref)
    assert old[b"main"] == PREVIOUS.encode() and fresh[b"main"] == NEW.encode()
    assert (
        fingerprint(old)
        == json.loads(Path("sixth_census.json").read_text())["refs_sha256"]
    )
    out.mkdir(exist_ok=True)
    fill(NEW)

    def rows(key):
        return [old.get(key, b"").decode(), fresh.get(key, b"").decode()]

    update = {
        k.decode(): rows(k)
        for k in sorted(set(old) | set(fresh))
        if old.get(k) != fresh.get(k)
    }
    changes = git("diff", "--name-status", "--no-renames", "-z", PREVIOUS, NEW).split(
        b"\0"
    )[:-1]
    names = list(zip(changes[::2], changes[1::2], strict=True))
    stats = Counter((op + b" " + path.split(b"/")[0]).decode() for op, path in names)
    dump(
        out / "seventh_changes.json",
        dict(
            heads=update,
            main=stats,
            total=len(names),
            paths=[p.decode() for op, p in names if audit.match(p)],
            manifest_sha256=hashlib.sha256(b"\0".join(changes)).hexdigest(),
        ),
    )
    previous = audit.BASE
    audit.BASE = NEW
    try:
        with chdir(ROOT):
            report = audit.audit(newref)
    finally:
        audit.BASE = previous
    assert fingerprint(fresh) == report["refs_sha256"]
    dump(out / "seventh_census.json", report)
    print("Main", report["main"], flush=True)
    script = BASE + ":tools/hcsn/erlang_flow_20261224/across.py"
    assert git("rev-parse", script).strip().decode() == EXPECTED
    with TemporaryDirectory(dir="..") as folder:
        tmp = Path(folder)
        shutil.copyfile("../across.py", tmp / "across.py")
        shutil.copyfile(out / "seventh_census.json", tmp / "census.json")
        record = json.loads(
            subprocess.check_output([sys.executable, str(tmp / "across.py"), newref])
        )
    dump(out / "seventh_across.json", record)
    print("Sources", record["sources"], record["metrics"]["bytes"], flush=True)


if __name__ == "__main__":
    run(*sys.argv[1:3], Path(sys.argv[3]).resolve())
