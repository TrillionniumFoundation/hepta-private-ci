#!/usr/bin/env python3
"""Execute the repository's Cargo workspace manifest gate once on fixed 054cc."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

COMMIT = "054cc78a4c32295b627f464f465b5c44ebefd54d"
TREE = "f060280a92bba94f7b4be2ef5ddb76e6cba2e198"
SCRIPT = ".github/scripts/verify_cargo_workspace_manifests.py"
SCRIPT_SHA = "a19465b7d04985a1ed127c34f32e7f4776bdd8bbbe3fefdd8b2d1564770994f1"


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")
    path.chmod(0o600)


def main():
    os.umask(0o077)
    worktree, artifacts = (Path(value) for value in sys.argv[1:])
    result_path = artifacts / "CARGO_WORKSPACE_MANIFEST_GATE_RESULT.json"
    inputs_path = artifacts / "CARGO_WORKSPACE_MANIFEST_GATE_INPUTS.json"
    assert not result_path.exists() and not inputs_path.exists()
    assert os.environ["PYTHONDONTWRITEBYTECODE"] == "1"
    assert identity(worktree / SCRIPT) == {"bytes": 6527, "sha256": SCRIPT_SHA}

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=worktree, text=True).strip()

    def state():
        paths = subprocess.check_output(["git", "ls-files", "-z", "--", "codex-rs/**/Cargo.toml", "codex-rs/Cargo.toml", "codex-rs/Cargo.lock", "codex-rs/.cargo/config.toml", SCRIPT], cwd=worktree).decode().split("\0")
        files = [{"path": path, **identity(worktree / path)} for path in sorted(set(paths)) if path]
        return {"source_commit": git("rev-parse", "HEAD"), "source_tree": git("rev-parse", "HEAD^{tree}"), "git_status": git("status", "--porcelain=v1", "--untracked-files=all"), "files": files}

    before = state()
    assert before["source_commit"] == COMMIT and before["source_tree"] == TREE
    assert before["git_status"] == ""
    save(inputs_path, before)
    command = [sys.executable, str(worktree / SCRIPT)]
    print(json.dumps({"stage": "cargo_workspace_manifest_gate_begin", "argv": command, "cwd": str(worktree), "source_commit": COMMIT, "source_tree": TREE, "inputs": identity(inputs_path)}), flush=True)
    began = time.monotonic()
    process = subprocess.run(command, cwd=worktree)
    step = {"argv": command, "cwd_relative_to_checkout": ".", "raw_script_returncode": process.returncode, "elapsed_seconds": time.monotonic() - began}
    print(json.dumps({"stage": "cargo_workspace_manifest_gate_returned", "step": step}), flush=True)
    after = state()
    unchanged = before == after
    result = {
        "schema": "hepta.ndu.cargo-workspace-manifest-native-gate.v1",
        "source_commit": COMMIT, "source_tree": TREE,
        "original_script": identity(worktree / SCRIPT), "driver": identity(Path(__file__)),
        "input_manifest": identity(inputs_path), "input_files_checked": len(before["files"]),
        "step": step, "source_and_inputs_unchanged": unchanged,
        "postflight_git_status": after["git_status"],
        "python_bytecode_writes_disabled": True, "cargo_build_executed": False,
        "tests_executed": False, "automatic_retry_performed": False,
        "subprocess_contract": "Original script retains cargo metadata --locked --offline --no-deps --format-version=1 and its original output policy.",
    }
    save(result_path, result)
    print(json.dumps(result, sort_keys=True), flush=True)
    if not unchanged:
        raise SystemExit(3)
    raise SystemExit(process.returncode)


if __name__ == "__main__":
    main()

