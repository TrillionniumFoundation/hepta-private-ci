#!/usr/bin/env python3
"""Verify the distributed source inventory; this does not restore missing Java."""
import hashlib
import json
from pathlib import Path


def main():
    mobile = Path(__file__).resolve().parents[2]
    manifest = json.loads((mobile / "PUBLIC_SOURCE_MANIFEST.json").read_text())
    records = manifest["source_records"]
    paths = set()
    for row in records:
        relative = row["path"]
        file = mobile / relative
        if relative in paths or file.is_symlink() or not file.is_file():
            raise ValueError("duplicate, symlink or absent source: " + relative)
        paths.add(relative)
        file.resolve(strict=True).relative_to(mobile)
        raw = file.read_bytes()
        if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError("source inventory differs: " + relative)
    actual = {p.relative_to(mobile).as_posix() for p in mobile.rglob("*")
              if p.is_file() and p.name not in ("PUBLIC_SOURCE_MANIFEST.json",
                                                "PUBLICATION_VALIDATION.json")}
    if actual != paths:
        raise ValueError("unlisted or absent publication files")
    java = manifest["owned_java_frozen_sources"]
    if len(java) != 65 or len({row["path"] for row in java}) != 65:
        raise ValueError("owned Java inventory differs")
    for row in java:
        file = mobile / row["path"]
        if hashlib.sha256(file.read_bytes()).hexdigest() != row["public_sha256"]:
            raise ValueError("owned source differs")
        if row["public_sha256"] != row["frozen018_sha256"]:
            normal = manifest["EOF_normalizations"].get(row["path"])
            if not normal or normal["original_sha256"] != row["frozen018_sha256"]:
                raise ValueError("undeclared publication normalization")
    if manifest["all_source_complete"] or manifest["missing_original_source_classes"] != 64:
        raise ValueError("missing original source limitation was removed")
    print(json.dumps({"passed": True, "files": len(records), "owned_java": len(java),
                      "known_missing_source_classes": 64, "full_source_build": False}))


if __name__ == "__main__":
    main()
