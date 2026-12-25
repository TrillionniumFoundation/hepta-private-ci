"""Refresh the frozen reference set; use separate, local-only Git names for each capture."""

from contextlib import chdir

from pathlib import Path
import json
import hashlib
import sys
import subprocess
from audit import audit, BASE
from across import git


def fingerprint(heads):
    return hashlib.sha256(
        b"\n".join(sorted(v + b" " + k for k, v in heads.items()))
    ).hexdigest()


def snapshot(ref):
    prefix = ref.encode() + b"/"
    output = git("for-each-ref", "--format=%(refname) %(objectname)", ref)
    return {
        name.removeprefix(prefix): sha
        for name, sha in [line.split() for line in output.splitlines()]
    }


def run(path, oldref, newref):
    old = snapshot(oldref)
    reference = json.loads(Path("../census.json").read_text())
    if fingerprint(old) != reference["refs_sha256"]:
        raise ValueError("old reference set mismatch")
    fresh = {
        k.removeprefix(b"refs/heads/"): v
        for v, k in (line.split() for line in Path(path).read_bytes().splitlines())
    }
    if fresh[b"main"].decode() != BASE or len(fresh) < 100:
        raise ValueError("main moved or incomplete snapshot")
    changed = [
        dict(
            ref=k.decode(),
            previous=old.get(k, b"").decode(),
            current=fresh.get(k, b"").decode(),
        )
        for k in sorted(set(old) | set(fresh))
        if fresh.get(k) != old.get(k)
    ]
    if not newref.startswith("refs/remotes/review-hcsn-"):
        raise ValueError("new local namespace required")
    if not snapshot(newref):
        missing = sorted(set(fresh.values()) - set(old.values()))
        if missing:
            git(
                "-c",
                "fetch.negotiationAlgorithm=noop",
                "fetch",
                "--quiet",
                "--no-tags",
                "--no-write-fetch-head",
                "--depth=1",
                "--filter=blob:none",
                "origin",
                "--stdin",
                input=b"\n".join(missing) + b"\n",
            )
        commands = b"".join(
            b"create " + newref.encode() + b"/" + k + b" " + v + b"\n"
            for k, v in fresh.items()
        )
        git("update-ref", "--stdin", input=commands)
    if snapshot(newref) != fresh:
        raise ValueError("local capture differs")
    with chdir(Path(__file__).resolve().parents[4]):
        data = audit(newref)
    for key in ["main", "tree", "matching_manifest_sha256"]:
        assert data[key] == reference[key]
    assert fingerprint(fresh) == data["refs_sha256"]
    Path("census.json").write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
    Path("head_delta.json").write_text(json.dumps(changed, indent=2) + "\n")
    print("Snapshot complete", len(fresh), len(changed), flush=True)
    # The original scanner verifies the local manifest against census.json beside
    # it. Use an isolated same-depth temporary directory in the existing checkout.
    import tempfile
    from shutil import copyfile

    with tempfile.TemporaryDirectory(dir="..") as d:
        tmp = Path(d)
        copyfile("../across.py", tmp / "across.py")
        copyfile("census.json", tmp / "census.json")
        raw = json.loads(
            subprocess.check_output([sys.executable, str(tmp / "across.py"), newref])
        )
    Path("across.json").write_text(json.dumps(raw, indent=2) + "\n")
    print("Sources", raw["sources"], raw["metrics"]["bytes"], flush=True)


if __name__ == "__main__":
    run(*sys.argv[1:])
