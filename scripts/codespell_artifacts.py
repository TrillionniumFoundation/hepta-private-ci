#!/usr/bin/env python3
"""Verify reviewed immutable bytes before excluding their exact paths from spelling.

This is an integrity check, not a diagnostic baseline generator. New records need
an explicit source and review; a changed artifact fails before any skip is emitted.
"""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import sys


SCHEMA = "hepta.codespell.preserved-artifacts.v1"
MANIFEST = "scripts/codespell_artifacts.json"
KINDS = {
    "binary",
    "captured_output",
    "captured_request",
    "frozen_source",
    "upstream_source",
}
CONTROLS = {
    ".codespellrc",
    ".codespellignore",
    ".github/workflows/codespell.yml",
    MANIFEST,
    "scripts/codespell_artifacts.py",
    "scripts/test_codespell_artifacts.py",
}


def unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError(f"duplicate manifest key: {key}")
        value[key] = item
    return value


def exact_path(root, name):
    if not isinstance(name, str) or not re.fullmatch(
        r"[A-Za-z0-9_.][A-Za-z0-9_./-]*", name
    ):
        raise ValueError("artifact path must be a literal relative path")
    relative = PurePosixPath(name)
    if (
        relative.is_absolute()
        or relative.as_posix() != name
        or any(part in {".", "..", ".git"} for part in relative.parts)
    ):
        raise ValueError(f"noncanonical artifact path: {name}")
    if name in CONTROLS:
        raise ValueError(f"spelling controls cannot exclude themselves: {name}")
    path = root
    for part in relative.parts:
        path = path / part
        if path.is_symlink():
            raise ValueError(f"artifact path contains a symbolic link: {name}")
    return path


def verify(root, manifest):
    if not isinstance(manifest, dict) or set(manifest) != {
        "schema",
        "review_base",
        "files",
    }:
        raise ValueError("unexpected manifest fields")
    if (
        manifest["schema"] != SCHEMA
        or not isinstance(manifest["review_base"], str)
        or not re.fullmatch(r"[0-9a-f]{40}", manifest["review_base"])
    ):
        raise ValueError("invalid manifest identity")
    entries = manifest["files"]
    if not isinstance(entries, list) or not entries:
        raise ValueError("manifest requires reviewed file records")
    seen = set()
    total_bytes = 0
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {
            "path",
            "bytes",
            "sha256",
            "kind",
            "source",
            "reason",
        }:
            raise ValueError("unexpected artifact fields")
        name = entry["path"]
        path = exact_path(root, name)
        if name in seen:
            raise ValueError(f"duplicate artifact path: {name}")
        seen.add(name)
        if entry["kind"] not in KINDS or any(
            not isinstance(entry[key], str) or not entry[key].strip()
            for key in ("source", "reason")
        ):
            raise ValueError(f"artifact requires a reviewed source and reason: {name}")
        if (
            type(entry["bytes"]) is not int
            or entry["bytes"] < 0
            or not isinstance(entry["sha256"], str)
            or not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"])
        ):
            raise ValueError(f"invalid artifact identity: {name}")
        before = path.lstat()
        if not stat.S_ISREG(before.st_mode) or before.st_size != entry["bytes"]:
            raise ValueError(f"artifact is not the reviewed regular file: {name}")
        raw = path.read_bytes()
        after = path.lstat()
        snapshot = lambda info: (
            info.st_dev,
            info.st_ino,
            info.st_size,
            info.st_mtime_ns,
            info.st_ctime_ns,
            info.st_mode,
        )
        if (
            snapshot(before) != snapshot(after)
            or len(raw) != entry["bytes"]
            or hashlib.sha256(raw).hexdigest() != entry["sha256"]
        ):
            raise ValueError(
                f"artifact bytes differ from the reviewed original: {name}"
            )
        total_bytes += len(raw)
    return {
        "skip": ",".join("./" + name for name in sorted(seen)),
        "files": len(seen),
        "bytes": total_bytes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[1]
    )
    parser.add_argument("--github-output", type=Path)
    args = parser.parse_args()
    try:
        root = args.root.resolve(strict=True)
        manifest = json.loads(
            (root / MANIFEST).read_text(encoding="utf-8"),
            object_pairs_hook=unique_object,
        )
        result = verify(root, manifest)
        if args.github_output is not None:
            with args.github_output.open("a", encoding="utf-8", newline="\n") as handle:
                handle.write("skip=" + result["skip"] + "\n")
        print(json.dumps(result, sort_keys=True))
    except (OSError, ValueError, TypeError) as error:
        print(f"preserved artifact check failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
