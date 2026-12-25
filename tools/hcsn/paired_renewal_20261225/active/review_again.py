"""Take a new immutable census while retaining the first two runs and their digests."""

import json
import sys
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory

from refresh import fingerprint, run, snapshot


def scan(remote_file, previous, new):
    data = Path(remote_file).resolve()
    reference = json.loads(Path("census.json").read_text())
    older = snapshot(previous)
    if fingerprint(older) != reference["refs_sha256"]:
        raise ValueError("previous refs")
    dest = Path.cwd()
    with TemporaryDirectory(dir="..") as tmp, chdir(tmp):
        run(str(data), "refs/remotes/window", new)
        current = snapshot(new)
        updates = [
            dict(
                ref=k.decode(),
                previous=older.get(k, b"").decode(),
                current=current.get(k, b"").decode(),
            )
            for k in sorted(set(older) | set(current))
            if older.get(k) != current.get(k)
        ]
        for label in ["census", "across"]:
            (dest / ("third_" + label + ".json")).write_bytes(
                Path(label + ".json").read_bytes()
            )
        (dest / "third_delta.json").write_text(json.dumps(updates, indent=1) + "\n")


if __name__ == "__main__":
    scan(*sys.argv[1:])
