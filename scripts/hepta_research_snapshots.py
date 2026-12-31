#!/usr/bin/env python3
"""Verify or export frozen research sources from exact, retained Git objects.

Exports go only to a new directory outside the checkout. No source is executed,
no working-tree file is replaced, and a missing historical object is an error.
"""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys

from hepta_ci_dependencies import ExactTree, git
from hepta_ci_history import prepare


ROOT = Path(__file__).resolve().parents[1]
INDEX = "research/source-snapshots/INDEX.json"
OID = re.compile(r"[0-9a-f]{40}\Z")
MAX_FILES = 4096
MAX_BYTES = 16 * 1024 * 1024
MAX_PATH = 180
SCHEMA_V1 = "hepta.research-source-snapshots.v1"
SCHEMA_V2 = "hepta.research-source-snapshots.v2"


def windows_path_units(value):
    """Count the UTF-16 code units used by Windows filesystem paths."""
    return len(value.encode("utf-16-le")) // 2


def source_commit(index, snapshot):
    """Bind each frozen tree without rebinding previously retired sources."""
    if index.get("schema") == SCHEMA_V1:
        if "source_commit" in snapshot:
            raise ValueError("per-snapshot source commits require the v2 schema")
        commit = index.get("source_commit")
    elif index.get("schema") == SCHEMA_V2:
        if "source_commit" in index:
            raise ValueError("v2 source commits belong to individual snapshots")
        commit = snapshot.get("source_commit")
    else:
        raise ValueError("unsupported snapshot index schema")
    if not isinstance(commit, str) or not OID.fullmatch(commit):
        raise ValueError("snapshot source must be an exact Git commit")
    return commit


def relative_path(value):
    if (
        not isinstance(value, str)
        or not value
        or re.search(r'[\\:<>"|?*\x00-\x1f]', value)
    ):
        raise ValueError("snapshot paths must be portable relative paths")
    path = PurePosixPath(value)
    if path.is_absolute() or path.as_posix() != value:
        raise ValueError("snapshot path is not canonical")
    for part in path.parts:
        if part.lower() in {".", "..", ".git"} or part.endswith((".", " ")):
            raise ValueError("snapshot path has a forbidden component")
        if re.fullmatch(r"(?i)(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?", part):
            raise ValueError("snapshot path is reserved on Windows")
    return value


def load_index(root):
    path = root / INDEX
    if path.stat().st_size > 2 * 1024 * 1024:
        raise ValueError("snapshot index exceeds the size bound")
    index = json.loads(path.read_bytes())
    if index.get("schema") not in {SCHEMA_V1, SCHEMA_V2}:
        raise ValueError("unsupported snapshot index schema")
    snapshots = index.get("snapshots")
    if not isinstance(snapshots, list) or not 0 < len(snapshots) <= 128:
        raise ValueError("invalid snapshot inventory")
    for snapshot in snapshots:
        if not isinstance(snapshot, dict):
            raise ValueError("invalid snapshot entry")
        source_commit(index, snapshot)
    identifiers = [snapshot.get("id") for snapshot in snapshots]
    if any(
        not isinstance(value, str) or not re.fullmatch(r"[a-z0-9-]+", value)
        for value in identifiers
    ) or len(set(identifiers)) != len(identifiers):
        raise ValueError("snapshot identifiers must be unique")
    return index


def source_payloads(root, index, snapshot):
    prefix = relative_path(snapshot["source_prefix"])
    expected_tree = snapshot["source_tree"]
    if not OID.fullmatch(expected_tree):
        raise ValueError("snapshot tree must be an exact Git object")
    commit = source_commit(index, snapshot)
    try:
        if git(root, "cat-file", "-t", commit).strip() != b"commit":
            raise ValueError("snapshot source must name a commit object")
        actual_tree = git(root, "rev-parse", f"{commit}:{prefix}").decode().strip()
        if actual_tree != expected_tree:
            raise ValueError("snapshot tree differs from the pinned source commit")
        modes = {}
        for record in git(root, "ls-tree", "-r", "-z", expected_tree).split(b"\0"):
            if record:
                header, name = record.split(b"\t", 1)
                modes[name.decode()] = header.split()[0].decode()
        with ExactTree(root, expected_tree) as tree:
            rows = snapshot["files"]
            if not isinstance(rows, list) or not 0 < len(rows) <= MAX_FILES:
                raise ValueError("snapshot file count exceeds the bound")
            names = [relative_path(row["path"]) for row in rows]
            if len(set(name.casefold() for name in names)) != len(names):
                raise ValueError("snapshot contains duplicate or colliding paths")
            if set(names) != set(tree.entries):
                raise ValueError("snapshot index does not cover the exact source tree")
            payloads = []
            total = 0
            for row in rows:
                name = row["path"]
                if windows_path_units(name) > MAX_PATH or row["mode"] not in {
                    "100644",
                    "100755",
                }:
                    raise ValueError("snapshot export path or mode is not portable")
                if (
                    tree.entries[name] != ("blob", row["blob"])
                    or modes[name] != row["mode"]
                ):
                    raise ValueError("snapshot blob differs from the pinned tree")
                data = tree.read(name)
                total += len(data)
                if total > MAX_BYTES:
                    raise ValueError("snapshot content exceeds the size bound")
                if (
                    len(data) != row["bytes"]
                    or hashlib.sha256(data).hexdigest() != row["sha256"]
                ):
                    raise ValueError("snapshot content identity mismatch: " + name)
                payloads.append((name, row["mode"], data))
            if len(rows) != snapshot["file_count"] or total != snapshot["total_bytes"]:
                raise ValueError("snapshot totals differ from the frozen inventory")
            return payloads
    except subprocess.CalledProcessError as error:
        raise ValueError(
            f"pinned source {commit} is unavailable; rerun with --fetch to fetch "
            "that exact commit from origin (the checkout will not be changed)"
        ) from error


def export(root, destination, payloads):
    destination = destination.absolute()
    resolved = destination.resolve()
    if resolved.is_relative_to(root.resolve()):
        raise ValueError("snapshot exports must be outside the source checkout")
    if destination.exists() or destination.is_symlink():
        raise ValueError("snapshot export destination must not exist")
    if not destination.parent.is_dir():
        raise ValueError("snapshot export parent directory must already exist")
    if any(
        windows_path_units(str(destination / name)) > 240 for name, _, _ in payloads
    ):
        raise ValueError("snapshot destination is too long; select a shorter directory")
    destination.mkdir(mode=0o700)
    try:
        for name, mode, data in payloads:
            path = destination / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(data)
            path.chmod(0o755 if mode == "100755" else 0o644)
    except BaseException:
        shutil.rmtree(destination)
        raise


def check_paths(root):
    names = git(root, "ls-files", "-z").decode().split("\0")[:-1]
    failures = [name for name in names if windows_path_units(name) > MAX_PATH]
    if failures:
        raise ValueError(
            "tracked paths exceed the 180 UTF-16 code unit checkout budget: "
            + repr(failures[:10])
        )
    return max(map(windows_path_units, names), default=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("verify", "export", "check-paths"))
    parser.add_argument("--snapshot")
    parser.add_argument("--destination", type=Path)
    parser.add_argument(
        "--fetch", action="store_true", help="fetch the exact pinned commit if missing"
    )
    args = parser.parse_args()
    try:
        if args.action == "check-paths":
            print(
                json.dumps(
                    {"maximum_tracked_path": check_paths(ROOT), "limit": MAX_PATH}
                )
            )
            return 0
        index = load_index(ROOT)
        snapshots = [
            row for row in index["snapshots"] if args.snapshot in {None, row["id"]}
        ]
        if not snapshots:
            raise ValueError("unknown snapshot identifier")
        if args.action == "export" and (not args.snapshot or args.destination is None):
            raise ValueError("export requires --snapshot and --destination")
        if args.fetch:
            commits = sorted({source_commit(index, row) for row in snapshots})
            prepare(ROOT, commits, with_blobs=True)
        for snapshot in snapshots:
            payloads = source_payloads(ROOT, index, snapshot)
            if args.action == "export":
                export(ROOT, args.destination, payloads)
            print(
                json.dumps(
                    {
                        "snapshot": snapshot["id"],
                        "source_commit": source_commit(index, snapshot),
                        "verified_files": len(payloads),
                        "verified_bytes": snapshot["total_bytes"],
                        "exported": args.action == "export",
                    },
                    sort_keys=True,
                )
            )
        return 0
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        subprocess.CalledProcessError,
    ) as error:
        print(f"research snapshot {args.action} failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
