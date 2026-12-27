#!/usr/bin/env python3
"""Materialize exact B1 source only; never imports or runs the study."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath

MANIFEST_SHA = "f9d7b1ee3f7adb6a2e0323ec96bde0205f0e314c0b7b38603f0f3e950d1219d5"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    overlay = Path(__file__).resolve().parent
    base = overlay.parent / "learn_a4_coordinator_v3"
    raw_manifest = (overlay / "SOURCE_MANIFEST_B1.json").read_bytes()
    if hashlib.sha256(raw_manifest).hexdigest() != MANIFEST_SHA:
        raise RuntimeError("B1 manifest identity differs")
    manifest = json.loads(raw_manifest)
    rows, seen = [], set()
    for row in manifest["files"]:
        rel = PurePosixPath(row["path"])
        if rel.is_absolute() or ".." in rel.parts or row["path"] in seen:
            raise RuntimeError("Non-contained or duplicate source member")
        seen.add(row["path"])
        local = overlay.joinpath(*rel.parts)
        origin = local if local.exists() else base.joinpath(*rel.parts)
        if origin.is_symlink() or not origin.is_file():
            raise RuntimeError("Missing original regular source: " + str(origin))
        raw = origin.read_bytes()
        if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise RuntimeError("Source identity differs: " + row["path"])
        rows.append((rel, raw))
    output = args.destination
    if output.exists() or output.is_symlink() or not output.parent.is_dir():
        raise RuntimeError("Destination must be new with an existing parent")
    output.mkdir(mode=0o700)
    for rel, raw in rows:
        target = output.joinpath(*rel.parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(raw)
    with (output / "SOURCE_MANIFEST_B1.json").open("xb") as stream:
        stream.write(raw_manifest)
    print(json.dumps({"status": "SOURCE_MATERIALIZED", "files": len(rows),
                      "manifest_sha256": MANIFEST_SHA,
                      "scientific_executions": 0, "destination": str(output)}))


if __name__ == "__main__":
    main()
