#!/usr/bin/env python3
"""Materialize and admit complete source data for the explicit GNU owner test."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

SCHEMA = "codex.hia.bazel-owner-source-snapshot.v1"
MARKER = "codex-rs/utils/cargo-bin/repo_root.marker"
BUILD = """package(default_visibility = ["//visibility:public"])
exports_files(["snapshot.json", "codex-rs/utils/cargo-bin/repo_root.marker"])
filegroup(name = "rust_sources", srcs = glob(["codex-rs/**/*.rs"]))
"""
MODULE = 'module(name = "hia_owner_audit_sources")\n'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked_rows(rows):
    require(isinstance(rows, list) and rows, "source manifest must be nonempty")
    names = []
    for row in rows:
        name = row["path"]
        require(isinstance(name, str) and name and not name.startswith("/"), "invalid source path")
        require(all(part not in ("", ".", "..") for part in name.split("/")), "unsafe source path")
        require(row["mode"] in ("100644", "100755", "120000"), "unsupported source mode")
        require(type(row["bytes"]) is int and row["bytes"] >= 0, "invalid byte count")
        require(len(row["sha256"]) == 64 and len(row["git_blob"]) == 40, "invalid source identity")
        names.append(name)
    require(names == sorted(set(names)), "source paths must be sorted and unique")
    return rows


def check_file(root, row, *, runfile=False):
    path = root / row["path"]
    if row["mode"] == "120000":
        require(not runfile and path.is_symlink(), "unexpected source symlink")
        value = os.readlink(path).encode()
    else:
        require(path.is_file(), f"missing source file: {row['path']}")
        require(runfile or not path.is_symlink(), "source checkout file changed to symlink")
        value = path.read_bytes()
        actual_mode = "100755" if path.stat().st_mode & 0o111 else "100644"
        require(actual_mode == row["mode"], f"executable mode changed: {row['path']}")
    require(len(value) == row["bytes"] and digest(value) == row["sha256"], f"source bytes changed: {row['path']}")
    blob = hashlib.sha1(f"blob {len(value)}\0".encode() + value).hexdigest()
    require(blob == row["git_blob"], f"source blob changed: {row['path']}")
    return value


def rust_members(root):
    workspace = root / "codex-rs"
    require(workspace.is_dir(), "complete codex-rs source root is missing")
    names, seen = [], set()
    for directory, dirs, files in os.walk(workspace, followlinks=True):
        real = Path(directory).resolve()
        require(real not in seen, "source directory alias or cycle")
        seen.add(real)
        dirs[:] = sorted(name for name in dirs if name != "target")
        for name in sorted(files):
            if name.endswith(".rs"):
                names.append((Path(directory) / name).relative_to(root).as_posix())
    return sorted(names)


def source_rows(rows):
    return [row for row in rows if row["path"].startswith("codex-rs/") and row["path"].endswith(".rs") and "target" not in row["path"].split("/")]


def prepare(args):
    root = Path(args.source_root).resolve(strict=True)
    output = Path(args.output)
    require(output.is_absolute() and not output.exists() and not output.is_symlink(), "output must be fresh and absolute")
    require(not output.resolve().is_relative_to(root), "snapshot output must be outside the source checkout")
    raw = Path(args.source_manifest).read_bytes()
    require(digest(raw) == args.source_manifest_sha256, "source manifest identity mismatch")
    rows = checked_rows(json.loads(raw))
    rust = source_rows(rows)
    require(rust and rust_members(root) == [row["path"] for row in rust], "Rust source membership mismatch")
    marker = next(row for row in rows if row["path"] == MARKER)
    for row in rows:
        check_file(root, row)
    output.mkdir(parents=True)
    for row in rust + [marker]:
        require(row["mode"] != "120000", "owner audit sources must be regular files")
        target = output / row["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(check_file(root, row))
        target.chmod(0o755 if row["mode"] == "100755" else 0o644)
    snapshot = {
        "schema": SCHEMA,
        "source_manifest_sha256": digest(raw),
        "source_file_count": len(rows),
        "rust_file_count": len(rust),
        "rust_bytes": sum(row["bytes"] for row in rust),
        "sources": rust,
        "marker": marker,
    }
    (output / "snapshot.json").write_text(json.dumps(snapshot, sort_keys=True, indent=2) + "\n")
    (output / "BUILD.bazel").write_text(BUILD)
    (output / "MODULE.bazel").write_text(MODULE)
    for row in rows:
        check_file(root, row)
    require(rust_members(root) == [row["path"] for row in rust], "source membership changed during snapshot")
    result = check_snapshot(output / "snapshot.json")
    print(json.dumps({"status": "prepared", "output": str(output), **result}, sort_keys=True))


def check_snapshot(manifest):
    manifest = Path(manifest).absolute()
    root = manifest.parent
    raw = manifest.read_bytes()
    snapshot = json.loads(raw)
    require(snapshot["schema"] == SCHEMA, "unsupported owner snapshot")
    rows = checked_rows(snapshot["sources"])
    require(rows == source_rows(rows), "snapshot contains a non-Rust audit row")
    require(snapshot["rust_file_count"] == len(rows), "snapshot count mismatch")
    require(snapshot["rust_bytes"] == sum(row["bytes"] for row in rows), "snapshot bytes mismatch")
    require(rust_members(root) == [row["path"] for row in rows], "declared owner source membership mismatch")
    require(snapshot["marker"]["path"] == MARKER, "wrong workspace marker")
    checked_rows([snapshot["marker"]])
    for row in rows + [snapshot["marker"]]:
        check_file(root, row, runfile=True)
    require((root / "codex-rs/hepta-memory-retrieval/src/generator_tests.rs").is_file(), "owner source is absent")
    return {
        "snapshot_sha256": digest(raw),
        "source_manifest_sha256": snapshot["source_manifest_sha256"],
        "rust_file_count": len(rows),
        "rust_bytes": snapshot["rust_bytes"],
        "workspace": str((root / "codex-rs").resolve()),
    }


def run(args):
    require(args.test_args == ["--include-ignored"], "full owner requires exactly --include-ignored and no filter")
    before = check_snapshot(args.manifest)
    require(Path.cwd().resolve() == Path(before["workspace"]), "test cwd is not the declared full source snapshot")
    binary = Path(args.binary).resolve(strict=True)
    print("HIA_OWNER_SOURCE_BEFORE " + json.dumps(before, sort_keys=True), flush=True)
    result = subprocess.run([str(binary), *args.test_args], check=False)
    after = check_snapshot(args.manifest)
    require(before == after, "owner audit source changed during tests")
    print("HIA_OWNER_SOURCE_AFTER " + json.dumps({**after, "owner_returncode": result.returncode}, sort_keys=True), flush=True)
    return result.returncode if result.returncode >= 0 else 128 - result.returncode


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    prep = commands.add_parser("prepare")
    prep.add_argument("--source-root", required=True)
    prep.add_argument("--source-manifest", required=True)
    prep.add_argument("--source-manifest-sha256", required=True)
    prep.add_argument("--output", required=True)
    owner = commands.add_parser("run")
    owner.add_argument("--manifest", required=True)
    owner.add_argument("--binary", required=True)
    owner.add_argument("test_args", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args)
        return 0
    if args.test_args[:1] == ["--"]:
        args.test_args = args.test_args[1:]
    return run(args)


if __name__ == "__main__":
    sys.exit(main())

