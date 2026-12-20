#!/usr/bin/env python3
"""Reassemble the already-recorded media bank; never run a model or overwrite data."""
import argparse
import hashlib
import json
from pathlib import Path

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    manifest = json.loads((root / "MANIFEST.json").read_text(encoding="utf-8"))
    if manifest["schema"] != "original-bank-lossless-archive-parts.v1":
        raise ValueError("unexpected manifest schema")
    parts = []
    for index, row in enumerate(manifest["parts"]):
        if row["name"] != f"part-{index:03d}.bin":
            raise ValueError("unexpected ordered part name")
        data = (root / row["name"]).read_bytes()
        if len(data) != row["bytes"] or hashlib.sha256(data).hexdigest() != row["sha256"]:
            raise ValueError(f"part identity mismatch: {row['name']}")
        parts.append(data)
    archive = b"".join(parts)
    actual_sha = hashlib.sha256(archive).hexdigest()
    if len(archive) != manifest["archive_bytes"] or actual_sha != manifest["archive_sha256"]:
        raise ValueError("combined archive identity mismatch")
    if manifest["archive_name"] != "bank_originals.tar.gz":
        raise ValueError("unexpected archive name")
    output = args.output or root.parent / manifest["archive_name"]
    reused = output.exists()
    if reused:
        existing = output.read_bytes()
        if existing != archive:
            raise FileExistsError(f"refusing to replace different bytes: {output}")
    else:
        with output.open("xb") as stream:
            stream.write(archive)
    if output.read_bytes() != archive:
        raise ValueError("output readback mismatch")
    print(json.dumps({
        "normal": True, "output": str(output.resolve()),
        "bytes": len(archive), "sha256": actual_sha,
        "parts_checked": len(parts), "existing_identical_output": reused,
        "science_reexecuted": False
    }))

if __name__ == "__main__":
    main()
