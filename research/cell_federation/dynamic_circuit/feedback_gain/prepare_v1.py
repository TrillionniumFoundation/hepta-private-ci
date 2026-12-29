#!/usr/bin/env python3
"""Freeze the actual new crate sources and prepare a leaf; no Rust build or tests."""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

LOCAL = "research/cell_federation/dynamic_circuit/feedback_gain"
RIDGE = "research/cell_federation/persistent_memory/online_head/ridge"
HELPER_COMMIT = "2cbd4cadb1e2bf5b3d500721f680adfc383a60c5"
CRATES = ("codex-rs/hepta-neuron", "codex-rs/hepta-types", "codex-rs/hepta-infer-core")
REUSED = ("execution_support_v1.py", "prepare_leaf_v1.py", "leaf_templates/Cargo.toml",
          "leaf_templates/Cargo.lock", "leaf_templates/nextest.toml")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > 4 * 1048576:
        raise ValueError("bounded regular single-link source required: " + str(path))
    raw = path.read_bytes()
    fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if fields(before) != fields(path.lstat()) or len(raw) != before.st_size:
        raise ValueError("source changed during read")
    return raw


def write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def main():
    if sys.flags.optimize != 0:
        raise ValueError("Python optimization must be disabled")
    sys.dont_write_bytecode = True
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--evidence-root", type=Path, required=True)
    args = parser.parse_args()
    work, evidence = args.worktree, args.evidence_root
    if not work.is_absolute() or not evidence.is_absolute():
        raise ValueError("absolute registered roots required")
    def git(*argv):
        return subprocess.check_output(["/usr/bin/git", "-C", str(work), *argv], timeout=60)
    head = git("rev-parse", "HEAD").decode().strip()
    if git("status", "--porcelain=v1"):
        raise ValueError("source worktree must be clean")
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
        "codex-rs/.cargo/config.toml", "codex-rs/.config/nextest.toml", "codex-rs/rust-toolchain.toml",
        "codex-rs/rustfmt.toml", "codex-rs/clippy.toml", "scripts/format.py",
        "scripts/just-shell.py", "scripts/run-nextest.py", "scripts/pyproject.toml", "scripts/uv.lock",
    }
    bound_names.update(name for name in tree if name.startswith(LOCAL + "/"))
    evidence.mkdir(mode=0o700)
    out = evidence / "source-freeze-v1"
    out.mkdir()
    def snapshot(name):
        mode, oid = tree[name]
        if mode not in ("100644", "100755"):
            raise ValueError("unsupported source mode")
        raw = read(work / name)
        actual_blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if actual_blob != oid:
            raise ValueError("actual source differs from committed Git blob")
        saved = write(out / "source" / name, raw)
        return {"path": name, "bytes": len(raw), "sha256": sha(raw), "mode": mode,
                "git_blob": oid, "snapshot": saved["path"]}
    crates = [snapshot(name) for name in crate_names]
    bounds = [snapshot(name) for name in sorted(bound_names)]
    by_name = {row["path"]: row for row in crates + bounds}
    reused = []
    helper = out / "reused"
    for name in REUSED:
        git_path = RIDGE + "/" + name
        raw = git("show", HELPER_COMMIT + ":" + git_path)
        oid = git("rev-parse", HELPER_COMMIT + ":" + git_path).decode().strip()
        saved = write(helper / name, raw)
        reused.append({"path": git_path, "source_commit": HELPER_COMMIT, "git_blob": oid,
                       "snapshot": saved["path"], "bytes": len(raw), "sha256": sha(raw)})
    sys.path.insert(0, str(helper))
    support = importlib.import_module("execution_support_v1")
    preparation = importlib.import_module("prepare_leaf_v1")
    for module in (support, preparation):
        if Path(module.__file__).resolve().parent != helper.resolve():
            raise ValueError("unexpected preparation import")
    checked = preparation.checked_templates(work, helper / "leaf_templates")
    protocol_row = by_name[LOCAL + "/PROTOCOL_V1.json"]
    protocol = json.loads(read(work / protocol_row["path"]))
    methods = re.findall(r"#\[test\]\s*fn\s+([A-Za-z0-9_]+)",
                         read(work / "codex-rs/hepta-neuron/src/memory_feedback_gain_tests.rs").decode())
    expected_names = ["memory_model::feedback_gain::tests::" + name for name in methods]
    if (len(expected_names) != 8 or [row["test"] for row in protocol["controls"]] != expected_names
            or protocol["helper_source_commit"] != HELPER_COMMIT
            or protocol["first_attempt_expected"]["profile_entered"] != 7
            or protocol["first_attempt_expected"]["check_entered"] != 97
            or protocol["first_attempt_expected"]["decode_entered"] != 12
            or protocol["first_attempt_expected"]["derive_entered"] != 14):
        raise ValueError("registered controls changed")
    leaf = evidence / "leaf-v1"
    leaf.mkdir()
    for row in crates:
        raw = support.checked_file(work / row["path"], row)
        target = leaf / row["path"]
        write(target, raw)
        target.chmod(int(row["mode"][-3:], 8))
    leaf_configs = []
    for name, destination in (
        ("Cargo.toml", "codex-rs/Cargo.toml"), ("Cargo.lock", "codex-rs/Cargo.lock"),
        ("nextest.toml", "codex-rs/.config/nextest.toml"),
    ):
        source = helper / "leaf_templates" / name
        raw = read(source)
        write(leaf / destination, raw)
        leaf_configs.append({"source": str(source), "destination": destination,
                             "bytes": len(raw), "sha256": sha(raw)})
    for name in ("codex-rs/rust-toolchain.toml", "codex-rs/clippy.toml", "codex-rs/.cargo/config.toml"):
        row = by_name[name]
        raw = support.checked_file(work / name, row)
        write(leaf / name, raw)
        leaf_configs.append({"source": name, "destination": name, "bytes": len(raw), "sha256": sha(raw)})
    config_home = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))
    user_config = config_home / "nextest/config.toml"
    if user_config.exists() or user_config.is_symlink():
        raise ValueError("unreviewed user nextest configuration")
    gate = ["just", "--justfile", str(work / "justfile"), "test", "--manifest-path",
            str(leaf / "codex-rs/Cargo.toml"), "--locked", "--offline", "--release", "--lib",
            "-p", "codex-hepta-neuron", "-E", "test(memory_model::feedback_gain::tests::)", "--test-threads", "1",
            "--success-output", "immediate", "--failure-output", "immediate", "--no-output-indent",
            "--status-level", "all", "--final-status-level", "all"]
    freeze = {
        "schema": "hepta.actual-feedback-gain.source-freeze.v1", "worktree": str(work),
        "worktree_head": head, "worktree_tree": git("rev-parse", "HEAD^{tree}").decode().strip(),
        "evidence_root": str(evidence), "crate_files": crates, "bound_files": bounds,
        "reused_files": reused, "helper_directory": str(helper), "leaf_config_files": leaf_configs,
        "protocol": protocol_row, "gate_argv": gate, "checked_templates": checked,
        "required_absent_user_configs": [str(user_config)],
        "ambient_config": {"XDG_CONFIG_HOME": os.environ.get("XDG_CONFIG_HOME"), "user_home_path": str(Path.home())},
        "actual_rust_builds": 0, "actual_tests": 0, "actual_model_calls": 0,
        "scope": "three complete crates and exact selected new numerical controls",
    }
    frozen_path = out / "SOURCE_FREEZE.json"
    frozen = write(frozen_path, encoded(freeze))
    for row in crates + bounds:
        support.checked_file(work / row["path"], row)
    support.verify_leaf(freeze, leaf)
    invoke = ["/opt/homebrew/bin/python3", str(work / LOCAL / "run_v1.py"),
              "--freeze", str(frozen_path), "--freeze-sha256", frozen["sha256"],
              "--evidence-root", str(evidence)]
    write(out / "INVOKE.json", encoded({"source_freeze": frozen, "gate": invoke,
        "actual_gate": gate, "environment": {"PYTHONDONTWRITEBYTECODE": "1", "PYTHONOPTIMIZE": "0"},
        "prepare_executed": True, "gate_executed": False}))
    write(out / "PREPARATION.json", encoded({"accepted": True, "source_freeze": frozen,
        "crate_files": len(crates), "bound_files": len(bounds), "reused_files": len(reused),
        "leaf_mappings": len(leaf_configs), "new_rust_builds": 0, "new_tests": 0, "new_model_calls": 0,
        "sources_and_leaf_verified": True}))
    print(json.dumps({"source_freeze": frozen, "head": head, "crate_files": len(crates),
                      "bound_files": len(bounds), "reused_files": len(reused), "new_model_calls": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
