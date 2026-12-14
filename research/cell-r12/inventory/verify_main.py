#!/usr/bin/env python3
"""Recompute the fixed-main byte manifest from Git without changing the worktree.

The original worktree scan followed one tracked symlink. This verifier resolves
symlinks only within the fixed tracked tree, preserving that explicit semantics.
It verifies bytes and package metadata, not line-by-line semantic correctness.
"""

import argparse
import collections
import gzip
import hashlib
import json
from pathlib import Path
import posixpath
import subprocess
import tomllib


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--inventory", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    root = args.inventory
    summary = json.loads((root / "main-summary.json").read_text())
    with gzip.open(root / "main-files.jsonl.gz", "rt") as stream:
        rows = [json.loads(line) for line in stream]
    expected = {row["path"]: row for row in rows}
    assert len(expected) == len(rows) == summary["tracked_files"]
    assert sum(row["bytes"] for row in rows) == summary["bytes"]
    packages = json.loads((root / "hepta-cargo.json").read_text())
    expected_packages = {row["path"]: row for row in packages}
    assert len(expected_packages) == len(packages) == summary["hepta_packages"]

    def git(*parts):
        return subprocess.run(
            ["git", "-C", str(args.repo), *parts],
            capture_output=True, check=True,
        ).stdout

    sha = summary["main_sha"]
    tree = git("rev-parse", sha + "^{tree}").decode().strip()
    assert tree == summary["main_tree"]
    entries = {}
    for record in git("ls-tree", "-r", "-z", "--full-tree", sha).split(b"\0"):
        if not record:
            continue
        metadata, raw_path = record.split(b"\t", 1)
        mode, kind, oid = metadata.decode().split()
        path = raw_path.decode("utf-8")
        assert path not in entries and kind == "blob", (path, kind)
        entries[path] = (mode, oid)
    assert set(entries) == set(expected)

    symlinks = []

    def resolved_oid(path, visited=()):
        assert path not in visited, "symlink cycle"
        mode, oid = entries[path]
        if mode != "120000":
            return oid
        target = git("cat-file", "blob", oid).decode("utf-8")
        assert not posixpath.isabs(target), "external symlink target"
        resolved = posixpath.normpath(posixpath.join(posixpath.dirname(path), target))
        assert resolved in entries, "symlink target outside tracked tree"
        return resolved_oid(resolved, (*visited, path))

    paths_by_oid = collections.defaultdict(list)
    for path, (mode, oid) in entries.items():
        target_oid = resolved_oid(path)
        paths_by_oid[target_oid].append(path)
        if mode == "120000":
            symlinks.append({"path": path, "link_blob": oid, "resolved_blob": target_oid})

    process = subprocess.Popen(
        ["git", "-C", str(args.repo), "cat-file", "--batch"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    assert process.stdin is not None and process.stdout is not None
    checked = {}
    checked_packages = {}
    try:
        for oid, paths in sorted(paths_by_oid.items()):
            process.stdin.write((oid + "\n").encode())
            process.stdin.flush()
            found, kind, length = process.stdout.readline().decode().split()
            assert found == oid and kind == "blob"
            body = process.stdout.read(int(length))
            assert len(body) == int(length) and process.stdout.read(1) == b"\n"
            assert hashlib.sha1(b"blob " + length.encode() + b"\0" + body).hexdigest() == oid
            digest = hashlib.sha256(body).hexdigest()
            for path in paths:
                actual = {"path": path, "bytes": len(body), "sha256": digest}
                assert actual == expected[path], f"byte-manifest mismatch: {path}"
                checked[path] = actual
                if path in expected_packages:
                    cargo = tomllib.loads(body.decode())
                    actual_package = {
                        "path": path, "package": cargo["package"]["name"],
                        "dependencies": cargo.get("dependencies", {}),
                        "dev_dependencies": cargo.get("dev-dependencies", {}),
                    }
                    assert actual_package == expected_packages[path], f"Cargo metadata mismatch: {path}"
                    checked_packages[path] = actual_package
        process.stdin.close()
        assert process.wait() == 0
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait()
    assert len(checked) == len(expected)
    assert len(checked_packages) == summary["hepta_packages"]
    extensions = dict(collections.Counter(Path(path).suffix.lower() for path in checked))
    assert extensions == summary["extension_counts"]
    assert sum(Path(path).suffix.lower() in {".hia", ".hepta"} for path in checked) == summary["hia_suffix_files"]
    result = {
        "schema": "hepta.fixed_main_byte_manifest_verification.v1",
        "main_sha": sha, "main_tree": tree,
        "tracked_file_records_verified": len(checked),
        "worktree_semantics_bytes_verified": sum(row["bytes"] for row in checked.values()),
        "unique_resolved_blob_objects_verified": len(paths_by_oid),
        "git_blob_hashes_verified": True,
        "hepta_package_metadata_verified": len(checked_packages),
        "symlink_semantics": "follow only targets within the fixed tracked Git tree",
        "symlinks": symlinks,
        "inputs_sha256": {
            name: hashlib.sha256((root / name).read_bytes()).hexdigest()
            for name in ["main-summary.json", "main-files.jsonl.gz", "hepta-cargo.json"]
        },
        "scope": "byte identity, file coverage, and Cargo metadata only; no line-by-line semantic review, execution tests, history or LFS-backend traversal",
    }
    encoded = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    if args.output:
        args.output.write_text(encoded)
    print(encoded)


if __name__ == "__main__":
    main()
