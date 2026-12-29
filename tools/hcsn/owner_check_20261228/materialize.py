"""Read pinned public source files from an existing local Git object database."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess


BASE = Path(__file__).resolve().parents[3]/"research/hcsn_owner_check_20261228"
PINS = json.loads((BASE/"SOURCES.json").read_bytes())


def require(ok, label):
    if not ok:
        raise ValueError(label)


def materialize(repo, output):
    output.mkdir(exist_ok=False)
    env = {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": "file"}
    for key, group in PINS["sources"].items():
        for name, record in group["files"].items():
            data = subprocess.check_output(["git", "-C", str(repo), "cat-file", "blob",
                                            group["commit"]+":"+name], env=env)
            require(sha256(data).hexdigest() == record["sha256"], name)
            dest = output/key/name
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as f:
                f.write(data)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repo", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    materialize(a.repo, a.output)
