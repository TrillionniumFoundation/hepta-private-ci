#!/usr/bin/env python3
"""Freeze committed numerical sources and exact leaf/gate commands without execution."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess

CRATES = ("codex-rs/hepta-neuron", "codex-rs/hepta-types", "codex-rs/hepta-infer-core")
LOCAL = "research/cell_federation/persistent_memory/online_head/rank_one"
RIDGE = "research/cell_federation/persistent_memory/online_head/ridge"
BASE = "e2ab54ecfd4e81ebcb4a2adaeed1e27160e31728"
FEATURE = "research/cell_federation/persistent_memory/online_head/feature_expansion"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def read(path):
    before = path.stat()
    if path.is_symlink() or not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("regular single-link original required: " + str(path))
    raw = path.read_bytes()
    fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if fields(before) != fields(path.stat()):
        raise ValueError("source changed during read: " + str(path))
    return raw

def write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}

def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--evidence-root", type=Path, required=True)
    args = parser.parse_args()
    work, evidence = args.worktree, args.evidence_root
    if not work.is_absolute() or not evidence.is_absolute():
        raise ValueError("absolute registered roots required")
    git = lambda *argv: subprocess.check_output(["git", "-C", str(work), *argv], timeout=60)
    head = git("rev-parse", "HEAD").decode().strip()
    if git("diff", "HEAD", "--name-only").strip():
        raise ValueError("commit reviewed source before freezing")
    untracked = [name.decode() for name in git("ls-files", "--others", "--exclude-standard", "-z").split(b"\0") if name]
    if any(not Path(name).name.startswith(".hepta-lock-") for name in untracked):
        raise ValueError("unreviewed non-lock untracked input")
    tree = {}
    for entry in git("ls-tree", "-r", "-z", "HEAD").split(b"\0"):
        if entry:
            metadata, name = entry.split(b"\t", 1)
            mode, kind, oid = metadata.decode().split()
            if kind == "blob":
                tree[name.decode()] = (mode, oid)
    crate_names = sorted(name for name in tree if any(name.startswith(root + "/") for root in CRATES))
    bound_names = {
        "AGENTS.md", "justfile", "defs.bzl", "codex-rs/Cargo.toml", "codex-rs/Cargo.lock",
        "codex-rs/.cargo/config.toml", "codex-rs/.config/nextest.toml",
        "codex-rs/rust-toolchain.toml", "codex-rs/rustfmt.toml", "codex-rs/clippy.toml",
        "scripts/format.py", "scripts/just-shell.py", "scripts/run-nextest.py",
        "scripts/pyproject.toml", "scripts/uv.lock",
    }
    bound_names.update(RIDGE + "/" + name for name in (
        "execution_support_v1.py", "prepare_leaf_v1.py", "run_controls_v1.py",
        "leaf_templates/Cargo.toml", "leaf_templates/Cargo.lock", "leaf_templates/nextest.toml"))
    bound_names.add(FEATURE + "/CONTROLS_V1.json")
    bound_names.update(name for name in tree if name.startswith(LOCAL + "/"))
    evidence.mkdir(mode=0o700, exist_ok=False)
    out = evidence / "source-freeze-v1"
    out.mkdir()
    def snapshot(name):
        mode, oid = tree[name]
        if mode not in ("100644", "100755"):
            raise ValueError("unsupported source mode: " + name)
        raw = read(work / name)
        if blob(raw) != oid:
            raise ValueError("actual source differs from committed Git blob: " + name)
        saved = write(out / "source" / name, raw)
        return {"path": name, "bytes": len(raw), "sha256": sha(raw),
                "git_blob": oid, "mode": mode, "snapshot": saved["path"]}
    crates = [snapshot(name) for name in crate_names]
    bounds = [snapshot(name) for name in sorted(bound_names)]
    by_name = {row["path"]: row for row in crates + bounds}
    protocol_row = by_name[LOCAL + "/CONTROLS_V1.json"]
    protocol = json.loads(read(work / protocol_row["path"]))
    if protocol["base_commit"] != BASE or len(protocol["controls"]) != 12:
        raise ValueError("fixed protocol/base changed")
    if sha(read(work / (LOCAL + "/DERIVATION_V1.md"))) != protocol["theory_sha256"]:
        raise ValueError("reviewed theory changed")
    leaf_config = []
    mappings = (
        (RIDGE + "/leaf_templates/Cargo.toml", "codex-rs/Cargo.toml"),
        (RIDGE + "/leaf_templates/Cargo.lock", "codex-rs/Cargo.lock"),
        (RIDGE + "/leaf_templates/nextest.toml", "codex-rs/.config/nextest.toml"),
        ("codex-rs/rust-toolchain.toml", "codex-rs/rust-toolchain.toml"),
        ("codex-rs/clippy.toml", "codex-rs/clippy.toml"),
        ("codex-rs/.cargo/config.toml", "codex-rs/.cargo/config.toml"),
    )
    for name, destination in mappings:
        row = by_name[name]
        leaf_config.append({"source": name, "destination": destination,
                            "bytes": row["bytes"], "sha256": row["sha256"]})
    leaf = evidence / "leaf-v1"
    gate = ["just", "--justfile", str(work / "justfile"), "test", "--manifest-path",
            str(leaf / "codex-rs/Cargo.toml"), "--locked", "--offline", "--release",
            "--lib", "-p", "codex-hepta-neuron", "--success-output", "immediate",
            "--failure-output", "immediate", "--no-output-indent", "--status-level", "all",
            "--final-status-level", "all", "--test-threads", "1", "--retries", "0"]
    patch = write(out / "SOURCE_REVIEW.patch", git("diff", "--no-ext-diff", BASE, head, "--"))
    freeze = {
        "schema": "hepta.memory-rank-one.source-freeze.v1",
        "status": "committed_sources_frozen_before_build_or_test",
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "worktree": str(work), "worktree_head": head, "base": BASE,
        "worktree_tree": git("rev-parse", "HEAD^{tree}").decode().strip(),
        "crate_files": crates, "bound_files": bounds, "leaf_config_files": leaf_config,
        "rank_one_protocol": protocol_row, "gate_argv": gate, "source_review_patch": patch,
        "actual_builds": 0, "actual_tests": 0, "actual_model_calls": 0,
        "ignored_untracked_lock_files": untracked,
        "scope": "Three complete numerical crates and their original recipe/configuration sources.",
    }
    frozen_path = out / "SOURCE_FREEZE.json"
    frozen = write(frozen_path, json_bytes(freeze))
    common = ["--freeze", str(frozen_path), "--freeze-sha256", frozen["sha256"],
              "--evidence-root", str(evidence)]
    invoke = {
        "source_freeze": frozen,
        "prepare": ["/opt/homebrew/bin/python3", str(work / RIDGE / "prepare_leaf_v1.py"), *common],
        "gate": ["/opt/homebrew/bin/python3", str(work / LOCAL / "run_rank_one_controls_v1.py"), *common],
        "actual_gate": gate,
        "environment": {"PYTHONDONTWRITEBYTECODE": "1"},
        "prepare_executed": False, "gate_executed": False,
    }
    write(out / "INVOKE.json", json_bytes(invoke))
    print(json.dumps({"source_freeze": frozen, "head": head, "crate_files": len(crates),
                      "bound_files": len(bounds), "leaf_mappings": len(leaf_config),
                      "source_patch": patch, "new_model_calls": 0}, sort_keys=True))

if __name__ == "__main__":
    main()
