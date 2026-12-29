"""Copy SOURCE_LOCK objects from an already authorized Git object database."""
import argparse
import json
from pathlib import Path
import subprocess
import time
from restore import exact_layout, git_identity, identity, load_lock, need, pin, safe, verify_git_files


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--git-repository", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--receipt", type=Path, required=True)
    ap.add_argument("--source-lock", type=Path, default=Path(__file__).with_name("SOURCE_LOCK.json"))
    args = ap.parse_args()
    started = time.perf_counter()
    lock = load_lock(args.source_lock)
    need(not args.output.exists(), "materialization destination must be absent")
    args.output.mkdir(parents=True)
    records = []
    for row in lock["files"]:
        spec = row["commit"]+":"+row["path"]
        object_id = subprocess.check_output(
            ["git", "-C", str(args.git_repository), "rev-parse", "--verify", spec],
            stderr=subprocess.PIPE).decode().strip()
        need(object_id == row["git_blob_sha1"], "fixed commit path identity")
        raw = subprocess.check_output(
            ["git", "-C", str(args.git_repository), "cat-file", "blob", object_id],
            stderr=subprocess.PIPE)
        need(identity(raw) == {k: row[k] for k in ("bytes", "sha256")}
             and git_identity(raw) == object_id, "Git bytes identity")
        dest = safe(args.output, row["path"])
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as stream:
            stream.write(raw)
        records.append({k: row[k] for k in ("path", "commit", "bytes", "sha256", "git_blob_sha1")})
    verify_git_files(args.output, lock)
    exact_layout(args.output, {r["path"] for r in lock["files"]})
    receipt = {"schema": "hepta.native-memory-gate-public-replay.git-materialization.v1",
               "files": records, "source_lock": pin(args.source_lock),
               "network_fetches": 0, "new_native_calls": 0, "new_training_steps": 0,
               "wall_seconds": time.perf_counter()-started}
    with args.receipt.open("x") as stream:
        json.dump(receipt, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"passed": True, "files": len(records), "wall_seconds": receipt["wall_seconds"]}))


if __name__ == "__main__":
    main()
