"""Bind current workspace and immutable native Memory backend source metadata.

This utility never imports the historical backend, downloads a model, executes a
binary, or starts a probe. Its receipts describe source identity, not production
authorization or evidence that a model or a control has executed.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess


def canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode()


def require_digest(value, label, length=64):
    if re.fullmatch(r"[0-9a-f]{" + str(length) + r"}", value) is None:
        raise ValueError(f"invalid {label}")
    return value


def file_identity(path, *, read=False):
    path = Path(path)
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise ValueError(f"regular file required: {path}")
    if read and before.st_size > 2 * 1024 * 1024:
        raise ValueError("bounded metadata file required")
    sha = hashlib.sha256()
    blob = hashlib.sha1(f"blob {before.st_size}\0".encode())
    chunks = []
    with path.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        if (before.st_dev, before.st_ino) != (opened.st_dev, opened.st_ino):
            raise ValueError("file changed while opening")
        while chunk := stream.read(1024 * 1024):
            sha.update(chunk)
            blob.update(chunk)
            if read:
                chunks.append(chunk)
        after = os.fstat(stream.fileno())
    final = path.lstat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    version = tuple(getattr(before, key) for key in fields)
    if any(
        tuple(getattr(row, key) for key in fields) != version for row in (after, final)
    ):
        raise ValueError("file changed while hashing")
    row = {
        "bytes": before.st_size,
        "sha256": sha.hexdigest(),
        "git_blob": blob.hexdigest(),
        "mode": "100755" if before.st_mode & 0o111 else "100644",
    }
    return row, b"".join(chunks) if read else None


def read_json(path, expected_sha256=None):
    row, data = file_identity(path, read=True)
    if expected_sha256 is not None:
        require_digest(expected_sha256, "expected metadata SHA256")
        if row["sha256"] != expected_sha256:
            raise ValueError("metadata differs from explicit expected SHA256")
    return json.loads(data), row


def git(root, *args):
    environment = {
        **os.environ,
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_TERMINAL_PROMPT": "0",
    }
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        environment.pop(key, None)
    return (
        subprocess.check_output(["git", "-C", str(root), *args], env=environment)
        .decode()
        .strip()
    )


def workspace_identity(root, expected_head):
    require_digest(expected_head, "expected workspace commit", length=40)
    root = Path(root).resolve(strict=True)
    if Path(git(root, "rev-parse", "--show-toplevel")).resolve() != root:
        raise ValueError("explicit workspace top-level required")
    head = git(root, "rev-parse", "HEAD")
    if head != expected_head or git(
        root, "status", "--porcelain=v1", "--untracked-files=all"
    ):
        raise ValueError("exact clean committed workspace required")
    tagged = git(root, "ls-files", "-v", "-z").split("\0")
    if any(row and (row[0] == "S" or row[0].islower()) for row in tagged):
        raise ValueError(
            "skip-worktree and assume-unchanged source flags are forbidden"
        )
    key_files = {}
    for name in (
        "codex-rs/Cargo.toml",
        "codex-rs/Cargo.lock",
        "codex-rs/rust-toolchain.toml",
    ):
        row = file_identity(root / name)[0]
        entry = git(root, "ls-tree", "-z", "HEAD", "--", name).split("\t", 1)[0].split()
        if entry != [row["mode"], "blob", row["git_blob"]]:
            raise ValueError("workspace key file differs from its exact committed blob")
        key_files[name] = row
    return {
        "root": str(root),
        "head": head,
        "tree": git(root, "rev-parse", "HEAD^{tree}"),
        "key_files": key_files,
        "tracked_and_untracked_status_clean": True,
        "ignored_outputs_not_source_attestation": True,
        "tracked_tree_is_git_status_not_full_byte_scan": True,
    }


def backend_identity(root, manifest_path, expected_manifest_sha256):
    root = Path(root).resolve(strict=True)
    manifest_path = Path(manifest_path).resolve(strict=True)
    manifest, manifest_identity = read_json(manifest_path, expected_manifest_sha256)
    require_digest(manifest["original_commit"], "original backend commit", length=40)
    files = {}
    for expected in manifest["files"]:
        name = expected["path"]
        relative = Path(name)
        if (
            not name
            or relative.is_absolute()
            or ".." in relative.parts
            or relative.as_posix() != name
            or name in files
        ):
            raise ValueError("unique closed relative backend path required")
        path = root / relative
        if not path.resolve(strict=True).is_relative_to(root):
            raise ValueError("backend member escaped its root")
        actual, _ = file_identity(path)
        if any(actual[key] != expected[key] for key in actual):
            raise ValueError(f"backend source differs: {name}")
        files[name] = actual
    actual_names = set()
    for directory, folders, names in os.walk(root, followlinks=False):
        for name in folders:
            if (Path(directory) / name).is_symlink():
                raise ValueError("backend directory links are not source members")
        for name in names:
            actual_names.add((Path(directory) / name).relative_to(root).as_posix())
    if actual_names != set(files):
        raise ValueError("backend contains a missing or extra source member")
    runtime_sources = {
        name: {"bytes": row["bytes"], "sha256": row["sha256"]}
        for name, row in files.items()
        if (
            Path(name).suffix == ".py"
            and Path(name).parent.as_posix()
            in ("scripts/memory_cell", "scripts/memory_cell_native")
        )
        or name == "scripts/memory_cell_network/model_child.py"
    }
    if len(runtime_sources) != manifest["runtime_python_files"]:
        raise ValueError("backend runtime fingerprint source set differs")
    return {
        "root": str(root),
        "original_commit": manifest["original_commit"],
        "manifest_path": str(manifest_path),
        "manifest_sha256": manifest_identity["sha256"],
        "files": files,
        "runtime_sources": runtime_sources,
        "runtime_source_map_sha256": hashlib.sha256(
            canonical(runtime_sources)
        ).hexdigest(),
        "source_map_is_not_model_runtime_digest": True,
    }


def inspect_sources(workspace, backend, manifest, expected_head, expected_manifest):
    before = workspace_identity(workspace, expected_head)
    frozen = backend_identity(backend, manifest, expected_manifest)
    if before != workspace_identity(workspace, expected_head):
        raise ValueError("workspace changed during source inspection")
    return {
        "schema": "hepta.native-memory.dual-source-binding.v1",
        "workspace": before,
        "backend": frozen,
        "adapter_sha256": file_identity(Path(__file__).resolve())[0]["sha256"],
        "metadata_only": True,
        "snapshot_is_not_a_filesystem_lock": True,
        "production_qualified": False,
        "historical_code_executed": False,
    }


def bind_config(args):
    sources, source_identity = read_json(args.sources, args.expected_sources_sha256)
    fresh = inspect_sources(
        sources["workspace"]["root"],
        sources["backend"]["root"],
        sources["backend"]["manifest_path"],
        sources["workspace"]["head"],
        sources["backend"]["manifest_sha256"],
    )
    if fresh != sources:
        raise ValueError("source identities changed before config binding")
    config, config_identity = read_json(args.config)
    inspection, inspection_identity = read_json(args.inspection)
    build, build_identity = read_json(args.build_receipt, args.expected_build_sha256)
    binary_identity, _ = file_identity(args.binary)
    if (
        type(build["exit_code"]) is not int
        or type(build["binary_bytes"]) is not int
        or build["binary_bytes"] <= 0
        or not isinstance(build["command"], list)
        or not all(isinstance(part, str) for part in build["command"])
        or not isinstance(build["toolchain"], str)
    ):
        raise ValueError("typed build metadata required")
    if (
        build["source_head"] != sources["workspace"]["head"]
        or build["source_tree"] != sources["workspace"]["tree"]
        or build["binary_sha256"] != binary_identity["sha256"]
        or build["binary_bytes"] != binary_identity["bytes"]
        or build["exit_code"] != 0
        or not build["command"]
        or not build["toolchain"]
    ):
        raise ValueError("pinned build receipt does not bind this source and binary")
    backend = sources["backend"]
    if Path(config["repo"]).resolve(strict=True) != Path(backend["root"]):
        raise ValueError("production config repo must be the immutable backend root")
    if inspection["runtime"]["sources"] != backend["runtime_sources"]:
        raise ValueError("inspection does not cover the exact backend source set")
    if (
        config["pins"]["runtime_digest"]
        != hashlib.sha256(canonical(inspection["runtime"])).hexdigest()
    ):
        raise ValueError("runtime inspection does not match the config pin")
    for field, name in (
        ("worker_sha256", "scripts/memory_cell_native/native_worker.py"),
        ("launcher_sha256", "scripts/memory_cell_network/model_child.py"),
    ):
        if config["pins"][field] != backend["files"][name]["sha256"]:
            raise ValueError("worker or launcher does not match the backend source")
    if fresh != inspect_sources(
        sources["workspace"]["root"],
        sources["backend"]["root"],
        sources["backend"]["manifest_path"],
        sources["workspace"]["head"],
        sources["backend"]["manifest_sha256"],
    ):
        raise ValueError("source identities changed during config binding")
    return {
        "schema": "hepta.native-memory.config-source-binding.v1",
        "source_binding_sha256": source_identity["sha256"],
        "workspace_head": sources["workspace"]["head"],
        "workspace_tree": sources["workspace"]["tree"],
        "backend_original_commit": backend["original_commit"],
        "backend_manifest_sha256": backend["manifest_sha256"],
        "backend_runtime_source_map_sha256": backend["runtime_source_map_sha256"],
        "adapter_sha256": sources["adapter_sha256"],
        "binary": binary_identity,
        "build_receipt_sha256": build_identity["sha256"],
        "config_sha256": config_identity["sha256"],
        "inspection_sha256": inspection_identity["sha256"],
        "config_and_worker_wire_unchanged": True,
        "caller_pinned_build_metadata_not_independent_attestation": True,
        "metadata_only": True,
        "snapshot_is_not_a_filesystem_lock": True,
        "production_qualified": False,
        "historical_code_executed": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("inspect")
    inspect.add_argument("--workspace-root", required=True)
    inspect.add_argument("--backend-root", required=True)
    inspect.add_argument("--backend-manifest", required=True)
    inspect.add_argument("--expected-workspace-head", required=True)
    inspect.add_argument("--expected-backend-manifest-sha256", required=True)
    bind = commands.add_parser("bind-config")
    for name in (
        "sources",
        "expected-sources-sha256",
        "config",
        "inspection",
        "build-receipt",
        "expected-build-sha256",
        "binary",
    ):
        bind.add_argument("--" + name, required=True)
    for command in (inspect, bind):
        command.add_argument("--out", required=True)
    args = parser.parse_args()
    if args.command == "inspect":
        result = inspect_sources(
            args.workspace_root,
            args.backend_root,
            args.backend_manifest,
            args.expected_workspace_head,
            args.expected_backend_manifest_sha256,
        )
        roots = (result["workspace"]["root"], result["backend"]["root"])
    else:
        result = bind_config(args)
        sources, _ = read_json(args.sources, args.expected_sources_sha256)
        roots = (sources["workspace"]["root"], sources["backend"]["root"])
    output = Path(args.out).absolute()
    if any(output.resolve().is_relative_to(Path(root)) for root in roots):
        raise ValueError("receipt output must remain outside both input source roots")
    with output.open("xb") as stream:
        stream.write(json.dumps(result, indent=2, sort_keys=True).encode() + b"\n")
        stream.flush()
        os.fsync(stream.fileno())
    print(
        json.dumps({"receipt": str(output), **file_identity(output)[0]}, sort_keys=True)
    )


if __name__ == "__main__":
    main()
