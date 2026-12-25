#!/usr/bin/env python3
"""Verify the frozen package; optionally restore the exact original audit files."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="New directory for original files")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    manifest = json.loads((root / "MANIFEST.json").read_text())
    restored = []
    for item in manifest["datasets"]:
        name = item["logical_name"]
        if Path(name).name != name or name in (".", ".."):
            raise ValueError("Unsafe output name")
        pieces = []
        for part in item["parts"]:
            relative = Path(part["path"])
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("Unsafe part path")
            path = root / relative
            if path.is_symlink() or not path.resolve().is_relative_to(root):
                raise ValueError("Part outside package")
            raw = path.read_bytes()
            if len(raw) != part["bytes"] or hashlib.sha256(raw).hexdigest() != part["sha256"]:
                raise ValueError(f"Part mismatch: {relative}")
            if len(raw) > manifest["part_limit_bytes"]:
                raise ValueError("Oversized part")
            pieces.append(raw)
        encoded = b"".join(pieces)
        if len(encoded) != item["stored_bytes"] or hashlib.sha256(encoded).hexdigest() != item["stored_sha256"]:
            raise ValueError(f"Stored stream mismatch: {name}")
        if item["storage_encoding"] == "gzip":
            data = gzip.decompress(encoded)
        elif item["storage_encoding"] == "identity":
            data = encoded
        else:
            raise ValueError("Unknown storage encoding")
        if len(data) != item["source_bytes"] or hashlib.sha256(data).hexdigest() != item["source_sha256"]:
            raise ValueError(f"Original content mismatch: {name}")
        restored.append((name, data))
    if args.out is not None:
        args.out.mkdir(parents=True, exist_ok=False)
        for name, data in restored:
            (args.out / name).write_bytes(data)
    print(json.dumps({"verified_datasets": len(restored), "audited_candidate": manifest["auditedCandidate"], "snapshot_sha256": manifest["snapshot_sha256"], "restored_to": str(args.out) if args.out is not None else None}))


if __name__ == "__main__":
    main()
