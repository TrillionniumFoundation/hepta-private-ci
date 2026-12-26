"""Refresh the tip census after main moved, preserving historical evidence."""

from contextlib import chdir
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import audit
from across import git, ROOT, BASE as SCANNER
from refresh import fingerprint, snapshot

NEW = "5bb826a44b29a15edfb3edafcae25be5f0c24461"
EXPECTED = "5b19713fe383ccc9ed56ee18983a00d515d0b0f1"


def dump(path, data):
    path.write_text(json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n")


def scan(ref, output):
    dest = Path(output).resolve()
    dest.mkdir(exist_ok=True)
    captured = snapshot(ref)
    if captured[b"main"] != NEW.encode() or len(captured) != 5902:
        raise ValueError("unexpected capture")
    previous = audit.BASE
    audit.BASE = NEW
    try:
        with chdir(ROOT):
            census = audit.audit(ref)
    finally:
        audit.BASE = previous
    if fingerprint(captured) != census["refs_sha256"]:
        raise ValueError("branch capture changed")
    dump(dest / "fourth_census.json", census)
    print("Pinned", census["heads"], census["main"], flush=True)
    changes = git("diff", "--name-status", "--no-renames", "-z", previous, NEW).split(
        b"\0"
    )[:-1]
    rows = list(zip(changes[::2], changes[1::2], strict=True))
    prefix = b"research/wsp_continuation_20261225_3b67/"
    assert all(k == b"A" and p.startswith(prefix) for k, p in rows)
    assert len(rows) == 592
    dump(
        dest / "fourth_changes.json",
        dict(
            previous=previous,
            current=NEW,
            files_added=len(rows),
            manifest_sha256=hashlib.sha256(b"\0".join(changes)).hexdigest(),
            path=prefix.decode(),
            matching_paths=[p.decode() for k, p in rows if audit.match(p)],
        ),
    )
    script = SCANNER + ":tools/hcsn/erlang_flow_20261224/across.py"
    assert git("rev-parse", script).strip().decode() == EXPECTED
    with TemporaryDirectory(dir="..") as tmp:
        cache = Path(tmp)
        shutil.copyfile("../across.py", cache / "across.py")
        shutil.copyfile(dest / "fourth_census.json", cache / "census.json")
        raw = json.loads(
            subprocess.check_output([sys.executable, str(cache / "across.py"), ref])
        )
    dump(dest / "fourth_across.json", raw)
    print("Sources", raw["sources"], raw["metrics"]["bytes"], flush=True)


if __name__ == "__main__":
    scan(*sys.argv[1:])
