"""Restore fixed published evidence with explicit metadata projections."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import time


def need(ok, label):
    if not ok:
        raise ValueError(label)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def pin(path):
    return identity(path.read_bytes())


def doc(path):
    return json.loads(path.read_bytes())


def safe(root, relative):
    part = PurePosixPath(relative)
    need(not part.is_absolute() and str(part) == relative
         and ".." not in part.parts and "\\" not in relative, "unsafe relative path")
    current = root
    need(not root.is_symlink(), "symlink root")
    for name in part.parts:
        current = current/name
        need(not current.is_symlink(), "symlink in evidence path")
    return current


def git_identity(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()


def load_lock(path):
    lock = doc(path)
    need(lock["schema"] == "hepta.native-memory-gate-public-replay.source-lock.v1", "lock schema")
    need(len(lock["files"]) == 102 and len({r["path"] for r in lock["files"]}) == 102, "102 unique Git files")
    need(len(lock["projected_metadata"]) == 4, "four explicit metadata projections")
    return lock


def verify_git_files(root, lock):
    for row in lock["files"]:
        raw = safe(root, row["path"]).read_bytes()
        need(identity(raw) == {k: row[k] for k in ("bytes", "sha256")}, "Git file pin: "+row["path"])
        need(git_identity(raw) == row["git_blob_sha1"], "Git object identity: "+row["path"])


def read_manifest(root, lock):
    path = safe(root, lock["manifest_path"])
    need(pin(path) == lock["manifest_identity"], "published manifest pin")
    manifest = doc(path)
    rows = manifest["files"]
    need(len(rows) == 50 and len({r["logical_path"] for r in rows}) == 50, "50 unique logical files")
    need([r for r in rows if r["redactions"]] == lock["projected_metadata"], "exact projection scope")
    for row in rows:
        need(row["encoding"] in ("identity", "gzip") and row["parts"], "supported public encoding")
        need(all(p["bytes"] <= 512000 for p in row["parts"]), "public part ceiling")
        if not row["redactions"]:
            need(row["original"] == row["public"], "unchanged original identity")
    return manifest


def exact_layout(root, expected):
    paths = list(root.rglob("*"))
    need(not any(p.is_symlink() for p in paths), "symlink in materialized tree")
    actual = {p.relative_to(root).as_posix() for p in paths if p.is_file()}
    need(actual == expected, "exact materialized file inventory")


def verification_summary(lock, manifest):
    return {
        "git_files_verified": len(lock["files"]),
        "logical_files_verified": len(manifest["files"]),
        "public_parts_verified": sum(len(r["parts"]) for r in manifest["files"]),
        "unchanged_original_files_verified": sum(not r["redactions"] for r in manifest["files"]),
        "projected_metadata_files": len(lock["projected_metadata"]),
        "public_manifest": lock["manifest_identity"],
        "projected_original_references": [{
            "logical_path": r["logical_path"], "original_declared": r["original"],
            "public_verified": r["public"], "redactions": r["redactions"],
            "private_original_bytes_verified": False
        } for r in lock["projected_metadata"]],
        "scope": "Original SHA references for the four projections are bound to the pinned published manifest. Their private preimages are not available or reconstructed."
    }


def verify_restored(root, lock):
    verify_git_files(root, lock)
    manifest = read_manifest(root, lock)
    prefix = lock["stage_prefix"]
    expected = {r["path"] for r in lock["files"]}
    for row in manifest["files"]:
        name = prefix+"/"+row["logical_path"]
        need(pin(safe(root, name)) == row["public"], "restored public pin: "+name)
        expected.add(name)
        for part in row["parts"]:
            path = prefix+"/public/"+part["path"]
            need(pin(safe(root, path)) == {k: part[k] for k in ("bytes", "sha256")}, "public part pin")
    exact_layout(root, expected)
    return verification_summary(lock, manifest)


def restore(published, output, lock):
    need(not output.exists(), "restoration destination must be absent")
    verify_git_files(published, lock)
    exact_layout(published, {r["path"] for r in lock["files"]})
    manifest = read_manifest(published, lock)
    output.mkdir(parents=True)
    for row in lock["files"]:
        dest = safe(output, row["path"])
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as stream:
            stream.write(safe(published, row["path"]).read_bytes())
    for row in manifest["files"]:
        parts = []
        for part in row["parts"]:
            raw = safe(published, lock["stage_prefix"]+"/public/"+part["path"]).read_bytes()
            need(identity(raw) == {k: part[k] for k in ("bytes", "sha256")}, "public part bytes")
            parts.append(raw)
        packed = b"".join(parts)
        if row["encoding"] == "gzip":
            with gzip.GzipFile(fileobj=io.BytesIO(packed)) as stream:
                raw = stream.read(row["public"]["bytes"]+1)
        else:
            raw = packed
        need(identity(raw) == row["public"], "decoded public identity")
        dest = safe(output, lock["stage_prefix"]+"/"+row["logical_path"])
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as stream:
            stream.write(raw)
    return verify_restored(output, lock)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--published", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--receipt", type=Path, required=True)
    ap.add_argument("--source-lock", type=Path, default=Path(__file__).with_name("SOURCE_LOCK.json"))
    args = ap.parse_args()
    started = time.perf_counter()
    lock = load_lock(args.source_lock)
    verified = restore(args.published, args.output, lock)
    receipt = {"schema": "hepta.native-memory-gate-public-replay.restore.v1",
               "passed": True, "source_lock": pin(args.source_lock),
               "verified": verified, "new_native_calls": 0, "new_training_steps": 0,
               "wall_seconds": time.perf_counter()-started}
    with args.receipt.open("x") as stream:
        json.dump(receipt, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"passed": True, "git_files": 102, "logical_files": 50,
                      "projected_metadata": 4, "wall_seconds": receipt["wall_seconds"]}))


if __name__ == "__main__":
    main()
