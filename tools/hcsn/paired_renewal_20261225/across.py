"""Rerun the previous cross-branch source scanner on this census, exact code identity."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

BASE = "12ef25af15e40b53b44b277e61d799f670127b4a"
ROOT = Path(__file__).resolve().parents[3]


def git(*args, **kwargs):
    return subprocess.check_output(["git", *args], cwd=ROOT, **kwargs)


def main(ref):
    refs = git("for-each-ref", "--format=%(objectname) %(refname)", ref)
    digest = hashlib.sha256(
        b"\n".join(sorted(refs.replace(ref.encode() + b"/", b"").splitlines()))
    ).hexdigest()
    if (
        digest
        != json.loads(Path(__file__).with_name("census.json").read_text())[
            "refs_sha256"
        ]
    ):
        raise ValueError("the branch set has changed")
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "heads").write_bytes(refs)
        script = root / "across.py"
        script.write_bytes(
            git("show", f"{BASE}:tools/hcsn/erlang_flow_20261224/across.py")
        )
        (root / "inventory.py").write_text(f"ROOT = {str(ROOT)!r}\n")
        cmd = [sys.executable, str(script), str(root / "heads")]
        subprocess.run(cmd + [str(root / "oids")], check=True)
        objects = (root / "oids").read_bytes().splitlines()
        lines = git(
            "--no-lazy-fetch",
            "cat-file",
            "--batch-check=%(objectname) %(objecttype)",
            input=b"\n".join(objects) + b"\n",
        ).splitlines()
        missing = [x.split()[0] for x in lines if x.endswith(b" missing")]
        for i in range(0, len(missing), 1800):
            git(
                "-c",
                "fetch.negotiationAlgorithm=noop",
                "-c",
                "fetch.unpacklimit=1",
                "fetch",
                "--no-tags",
                "--no-recurse-submodules",
                "--no-write-fetch-head",
                "--filter=blob:none",
                "origin",
                "--stdin",
                input=b"\n".join(missing[i : i + 1800]) + b"\n",
            )
        print(subprocess.check_output(cmd).decode().strip())


if __name__ == "__main__":
    main(sys.argv[1])
