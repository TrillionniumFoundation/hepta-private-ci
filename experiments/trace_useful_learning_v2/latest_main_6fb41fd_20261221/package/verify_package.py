#!/usr/bin/env python3
"""Read-only identity verification of this audit delivery; no science runs."""

from __future__ import annotations

import argparse
import hashlib
import json
import stat
from pathlib import Path, PurePosixPath


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify(root: Path) -> dict:
    if root.is_symlink() or not root.is_dir():
        raise ValueError("package root must be a real directory")
    manifest_path = root / "PACKAGE_MANIFEST.json"
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes)
    if manifest.get("schema") != "hepta_latest_main_audit_package_v1":
        raise ValueError("unexpected manifest schema")
    excluded = {"PACKAGE_MANIFEST.json", "CHECKSUMS.sha256"}
    if set(manifest["excluded_self_referential_files"]) != excluded:
        raise ValueError("unexpected manifest exclusions")
    expected = {}
    for item in manifest["files"]:
        name = item["path"]
        path = PurePosixPath(name)
        if path.is_absolute() or ".." in path.parts or str(path) != name:
            raise ValueError("noncanonical manifest path")
        if name in expected or name in excluded:
            raise ValueError("duplicate or excluded manifest path")
        expected[name] = item
    actual = set()
    for path in root.rglob("*"):
        mode = path.lstat().st_mode
        if stat.S_ISLNK(mode) or not (stat.S_ISDIR(mode) or stat.S_ISREG(mode)):
            raise ValueError(f"special filesystem entry: {path}")
        if stat.S_ISREG(mode):
            actual.add(path.relative_to(root).as_posix())
    if actual != set(expected) | excluded:
        raise ValueError("package file set differs from manifest")
    measured = {}
    total = 0
    for name, item in sorted(expected.items()):
        path = root / name
        data = path.read_bytes()
        identity = {
            "bytes": len(data),
            "sha256": sha256(data),
            "mode": f"{stat.S_IMODE(path.stat().st_mode):04o}",
        }
        if any(identity[key] != item[key] for key in identity):
            raise ValueError(f"package file identity differs: {name}")
        measured[name] = identity["sha256"]
        total += len(data)
    measured["PACKAGE_MANIFEST.json"] = sha256(manifest_bytes)
    checksums = "".join(f"{digest}  {name}\n" for name, digest in sorted(measured.items()))
    checksums_bytes = (root / "CHECKSUMS.sha256").read_bytes()
    if checksums_bytes != checksums.encode("utf-8"):
        raise ValueError("CHECKSUMS differs from measured identities")
    return {
        "status": "PASS",
        "scope": "file identity only; no model, solver, compiler or restoration execution",
        "manifest_entries": len(expected),
        "total_files": len(actual),
        "manifest_payload_bytes": total,
        "manifest_sha256": sha256(manifest_bytes),
        "checksums_sha256": sha256(checksums_bytes),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    print(json.dumps(verify(args.root.absolute()), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
