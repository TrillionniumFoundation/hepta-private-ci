"""Explicit predecessor checkpoints and source pins for a research continuation."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PRIOR = HERE.parent / "cell-native-policy-consumer"
PRIOR_COMMIT = "74f5aa007682097b2bcda14ae2f93acb5ff07105"
PRIOR_MANIFEST = "da47092828259c522eb326d52952d66da082857d6f48a67fc9bb067b63ecbc72"
FORWARD_COMMIT = "616e2c1794badfeca74f1a612eef00a3b04f12ad"
FILES = ("pins.py", "native_provider.py", "execution_owner.py", "evaluation.py", "consumer.py", "run.py", "PROTOCOL.json", "README.md")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def load(args):
    sys.path.insert(0, str(PRIOR))
    import bootstrap
    previous = bootstrap.load(args.research_root, args.upstream_source, source_commit=PRIOR_COMMIT)
    files = {}
    for name in FILES:
        current = (HERE / name).read_bytes()
        if not args.development:
            if not args.source_commit or len(args.source_commit) != 40 or any(c not in "0123456789abcdef" for c in args.source_commit):
                raise ValueError("formal execution requires an exact published source commit")
            committed = subprocess.check_output(["git", "-C", str(ROOT), "show",
                args.source_commit + ":qualification/cell-native-execution-migration/" + name])
            if current != committed:
                raise ValueError("execution source differs from its published Git object: " + name)
        files["qualification/cell-native-execution-migration/" + name] = hashlib.sha256(current).hexdigest()
    for name in ("linear_q24.hepta", "qualify.py", "PROTOCOL.md", "README.md", "PROTOCOL_MANIFEST.json"):
        relative = "qualification/cell-hia-native-inference/" + name
        committed = subprocess.check_output(["git", "-C", str(ROOT), "show", FORWARD_COMMIT + ":" + relative])
        if (ROOT / relative).read_bytes() != committed:
            raise ValueError("frozen native forward source differs")
        files[relative] = hashlib.sha256(committed).hexdigest()
    return {"root": str(ROOT), "files": files, "predecessor_sources": previous,
            "source_commit": args.source_commit, "development": args.development,
            "prior_source_commit": PRIOR_COMMIT, "forward_source_commit": FORWARD_COMMIT}


def verify(record):
    import bootstrap
    bootstrap.verify(record["predecessor_sources"])
    if any(sha(Path(record["root"]) / name) != expected for name, expected in record["files"].items()):
        raise ValueError("frozen execution sources changed")


def restore(predecessor, output):
    """Continue one exact SQLite checkpoint; retain its original history."""
    manifest_path = PRIOR / "evidence/run_01/MANIFEST.json"
    if sha(manifest_path) != PRIOR_MANIFEST:
        raise ValueError("predecessor evidence manifest changed")
    manifest = json.loads(manifest_path.read_text())
    entry = next(item for item in manifest["archives"] if item["archive"] == "formal_001.tar.gz")
    records = {**entry["members"], **entry["referenced_immutable_files"]}
    copied = {}
    for name, expected in records.items():
        relative = name.removeprefix("formal_001/")
        source = predecessor / relative
        if relative in ("process.stdout", "process.stderr") and not source.is_file():
            source = Path(str(predecessor) + "." + relative.split(".")[1])
        if source.is_symlink() or not source.is_file() or source.stat().st_size != expected["bytes"] or sha(source) != expected["sha256"]:
            raise ValueError("predecessor file differs: " + relative)
        target = output / "owner.sqlite" if relative == "owner.sqlite" else output / "predecessor" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(source.read_bytes())
        copied[relative] = {"sha256": expected["sha256"], "bytes": expected["bytes"]}
    write(output / "PREDECESSOR.json", {"manifest_sha256": PRIOR_MANIFEST, "files": copied,
        "scope": "isolated continuation of the exact prior SQLite checkpoint; one working owner database"})
    config = json.loads((output / "predecessor/CONFIG.json").read_text())
    root = output / "predecessor"
    config.update(output=str(root), artifact_root=str(root / "inputs/artifacts"), score_root=str(root / "inputs/score"))
    return config
