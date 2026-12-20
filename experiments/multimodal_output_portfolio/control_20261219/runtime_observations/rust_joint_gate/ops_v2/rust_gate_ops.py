#!/usr/bin/env python3
"""Prepare one frozen Rust checkout and retain the three normal repo gates."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tarfile
import time
import tomllib
import xml.etree.ElementTree as ET


SOURCE_COMMIT = "55b334debb0b877d5b29302c35862cdff85e6476"
SOURCE_TREE = "36c24e3e9b34b5ee958a8e787fdfca8db058fa47"
BASE_COMMIT = "f0931da990df5dc7e640b74960d999fe170605c6"
TASK = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-3179-joint-world-model-rust-55b334de-20261219-v2")
SOURCE = TASK / "source"
TARGET = TASK / "target"
EVIDENCE = TASK / "evidence"
OPS_PATH = "experiments/multimodal_output_portfolio/control_20261219/runtime_observations/rust_joint_gate/ops_v2"
PREFIXES = ("codex-rs/", "docs/", "scripts/", ".cargo/")
CHANGED = (
    "codex-rs/hepta-bellman-operator/src/dataset_bound.rs",
    "codex-rs/hepta-bellman-operator/src/dataset_bound_tests.rs",
    "codex-rs/hepta-bellman-operator/src/joint_world_model_tests.rs",
    "codex-rs/hepta-bellman-operator/src/loaded_tests.rs",
    "experiments/multimodal_output_portfolio/control_20261219/joint_world_model_v1/TEST_HARNESS_FIX_ZH.md",
)
REQUIRED_TESTS = (
    "joint_law_distinguishes_equal_marginals_with_different_nonlinear_value",
    "joint_law_preserves_reward_dispersion_even_for_one_next_state",
    "joint_fit_is_permutation_invariant_and_keeps_exact_thirds",
    "joint_prediction_partitions_actions_and_abstains_on_unsupported_pairs",
    "joint_fit_extends_the_operation_budget_and_observes_cancellation",
    "joint_fit_preserves_existing_row_validation",
    "verified_joint_fit_preserves_the_receipt_bound_rows",
    "distinct_process_load_changes_prediction_and_rolls_back_without_retraining",
)
OPERATIONS_IDENTITY = {}


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, sort_keys=True)
        stream.write("\n")


def identity(path):
    before = path.lstat()
    sha256, blob = hashlib.sha256(), hashlib.sha1()
    if stat.S_ISLNK(before.st_mode):
        raw = os.fsencode(os.readlink(path))
        sha256.update(raw)
        blob.update(f"blob {len(raw)}\0".encode() + raw)
        mode, size = "120000", len(raw)
    elif stat.S_ISREG(before.st_mode):
        size = before.st_size
        mode = "100755" if before.st_mode & 0o111 else "100644"
        blob.update(f"blob {size}\0".encode())
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                sha256.update(chunk)
                blob.update(chunk)
    else:
        raise ValueError(f"unexpected source kind: {path}")
    after = path.lstat()
    if (before.st_size, before.st_mtime_ns, before.st_mode) != (after.st_size, after.st_mtime_ns, after.st_mode):
        raise ValueError(f"source changed during read: {path}")
    return {"bytes": size, "mode": mode, "sha256": sha256.hexdigest(), "git_blob": blob.hexdigest()}


def resources():
    relative = next(line[3:] for line in Path("/proc/self/cgroup").read_text().splitlines() if line.startswith("0::"))
    group = Path("/sys/fs/cgroup") / relative.lstrip("/")
    value = {name: (group / name).read_text().strip() for name in ("memory.max", "cpu.max", "memory.current", "cpu.stat")}
    if value["memory.max"] != "2147483648" or value["cpu.max"] != "100000 100000":
        raise ValueError(f"resource qualification failed: {value}")
    return value


def environment():
    env = {key: os.environ[key] for key in ("HOME", "LANG", "LC_ALL", "TMPDIR", "CARGO_HOME", "RUSTUP_HOME") if key in os.environ}
    env.update({
        "PATH": "/home/qian-qi/.cargo/bin:/home/qian-qi/.local/bin:/usr/local/bin:/usr/bin:/bin",
        "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1",
        "RUSTUP_TOOLCHAIN": "1.96.0-x86_64-unknown-linux-gnu",
        "RUSTUP_AUTO_INSTALL": "0", "RUSTUP_SKIP_UPDATE_CHECK": "1",
        "CARGO_BUILD_JOBS": "1", "CARGO_TARGET_DIR": str(TARGET),
        "NEXTEST_TEST_THREADS": "1", "RUST_TEST_THREADS": "1",
        "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
    })
    return env


def git_output(*args):
    return subprocess.check_output(["git", *args], cwd=SOURCE, env=environment())


def run_command(label, argv, cwd, *, input_text=None, required=True):
    directory = EVIDENCE / "commands"
    directory.mkdir(parents=True, exist_ok=True)
    entry = {"argv": argv, "cwd": str(cwd), "started_unix": time.time(), "resource_before": resources()}
    write_json(directory / f"{label}.started.json", entry)
    print(json.dumps({"phase": label, "state": "started"}), flush=True)
    start = time.monotonic()
    with (directory / f"{label}.stdout").open("xb") as out, (directory / f"{label}.stderr").open("xb") as err:
        process = subprocess.run(argv, cwd=cwd, env=environment(), input=input_text.encode() if input_text is not None else None, stdout=out, stderr=err, check=False)
    entry.update({"returncode": process.returncode, "wall_seconds": time.monotonic() - start, "resource_after": resources()})
    write_json(directory / f"{label}.finished.json", entry)
    print(json.dumps({"phase": label, "state": "finished", "returncode": process.returncode}), flush=True)
    if required and process.returncode:
        raise RuntimeError(f"{label} exited {process.returncode}")
    return entry


def selected(path):
    return "/" not in path or path.startswith(PREFIXES) or path in CHANGED


def manifest(*, require_frozen):
    entries = []
    for row in git_output("ls-tree", "-r", "-z", SOURCE_COMMIT).split(b"\0"):
        if not row:
            continue
        metadata, encoded_path = row.split(b"\t", 1)
        path = os.fsdecode(encoded_path)
        if not selected(path):
            continue
        mode, kind, oid = metadata.decode().split()
        if kind != "blob":
            raise ValueError(f"non-blob selected source: {path}")
        observed = identity(SOURCE / path)
        observed.update({"path": path, "frozen_git_blob": oid, "frozen_mode": mode})
        if require_frozen and (observed["git_blob"] != oid or observed["mode"] != mode):
            raise ValueError(f"frozen source mismatch: {path}")
        entries.append(observed)
    return entries


def snapshot(label, *, require_frozen=False):
    rows = manifest(require_frozen=require_frozen)
    folder = EVIDENCE / label
    folder.mkdir(exist_ok=False)
    write_json(folder / "MANIFEST.json", rows)
    for row in rows:
        if row["path"] in CHANGED or row["git_blob"] != row["frozen_git_blob"] or row["mode"] != row["frozen_mode"]:
            output = folder / "files" / row["path"]
            output.parent.mkdir(parents=True, exist_ok=True)
            if row["mode"] == "120000":
                output.with_name(output.name + ".symlink.txt").write_bytes(os.fsencode(os.readlink(SOURCE / row["path"])))
            else:
                shutil.copyfile(SOURCE / row["path"], output)
    (folder / "DIFF.patch").write_bytes(git_output("diff", "--binary", "--no-ext-diff", SOURCE_COMMIT, "--"))
    status = git_output("status", "--porcelain=v1", "-z", "--untracked-files=all")
    (folder / "STATUS.z").write_bytes(status)
    return {"manifest": identity(folder / "MANIFEST.json"), "git_status_bytes": len(status), "changed_paths": [row["path"] for row in rows if row["git_blob"] != row["frozen_git_blob"] or row["mode"] != row["frozen_mode"]]}


def prepare():
    TASK.mkdir(exist_ok=False)
    EVIDENCE.mkdir()
    SOURCE.mkdir()
    result = {"schema": "hepta.rust-joint-gate.prepare.v2", "ready": False, "source_commit": SOURCE_COMMIT, "base_commit": BASE_COMMIT, "operations_identity": OPERATIONS_IDENTITY, "resource_before": resources()}
    try:
        run_command("prepare_01_init", ["git", "init", "--quiet"], SOURCE)
        run_command("prepare_02_line_endings", ["git", "config", "core.autocrlf", "false"], SOURCE)
        run_command("prepare_03_origin", ["git", "remote", "add", "origin", "https://github.com/TrillionniumFoundation/hepta-private-ci.git"], SOURCE)
        run_command("prepare_04_fetch", ["git", "fetch", "--no-tags", "--depth=2", "--filter=blob:none", "origin", SOURCE_COMMIT], SOURCE)
        run_command("prepare_05_sparse_init", ["git", "sparse-checkout", "init", "--no-cone"], SOURCE)
        patterns = "/*\n!/*/\n/codex-rs/\n/docs/\n/scripts/\n/.cargo/\n" + "".join("/" + path + "\n" for path in CHANGED if not path.startswith(PREFIXES))
        run_command("prepare_06_sparse_set", ["git", "sparse-checkout", "set", "--no-cone", "--stdin"], SOURCE, input_text=patterns)
        run_command("prepare_07_checkout", ["git", "checkout", "--detach", SOURCE_COMMIT], SOURCE)
        actual_tree = git_output("rev-parse", "HEAD^{tree}").decode().strip()
        actual_parent = git_output("rev-parse", "HEAD^").decode().strip()
        actual_changed = git_output("diff", "--name-only", BASE_COMMIT, SOURCE_COMMIT).decode().splitlines()
        if actual_tree != SOURCE_TREE or actual_parent != BASE_COMMIT or tuple(actual_changed) != CHANGED:
            raise ValueError("source tree, parent, or changed path identity differs")
        if git_output("status", "--porcelain=v1", "-z"):
            raise ValueError("new checkout is not clean")
        result.update({"source_tree": actual_tree, "before": snapshot("before", require_frozen=True), "ready": True})
    except Exception as error:
        result["error"] = {"type": type(error).__name__, "message": str(error)}
    finally:
        result["resource_after"] = resources()
        write_json(EVIDENCE / "PREPARATION_RESULT.json", result)
        print(json.dumps(result), flush=True)
    return 0 if result["ready"] else 1


def junit_report_path():
    workspace = SOURCE / "codex-rs"
    config = tomllib.loads((workspace / ".config/nextest.toml").read_text())
    local = config["profile"]["local"]
    if local.get("inherits", "default") != "default":
        raise ValueError("unexpected frozen nextest profile inheritance")
    settings = {**config["profile"]["default"].get("junit", {}), **local.get("junit", {})}
    path = workspace / config.get("store", {}).get("dir", "target/nextest") / "local" / settings["path"]
    if not path.resolve().is_relative_to(workspace.resolve()):
        raise ValueError("JUnit store escaped the isolated source workspace")
    return path


def retain_junit():
    destination = EVIDENCE / "junit"
    destination.mkdir(exist_ok=False)
    path = junit_report_path()
    summaries = []
    if path.is_file():
        output = destination / "local" / "junit.xml"
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, output)
        row = {"path": str(path.relative_to(SOURCE)), **identity(output)}
        try:
            tree = ET.fromstring(output.read_bytes())
            cases = list(tree.iter("testcase"))
            row["testcases"] = [{"name": case.get("name"), "classname": case.get("classname"), "children": [child.tag for child in case]} for case in cases]
        except ET.ParseError as error:
            row["parse_error"] = str(error)
        summaries.append(row)
    write_json(destination / "SUMMARY.json", {"expected_original_path": str(path), "reports": summaries})
    return summaries

def gates():
    prepared = json.loads((EVIDENCE / "PREPARATION_RESULT.json").read_text())
    if not prepared["ready"]:
        raise ValueError("source preparation did not qualify")
    write_json(EVIDENCE / "GATES_STARTED.json", {"resource_before": resources(), "started_unix": time.time(), "source_commit": SOURCE_COMMIT, "operations_identity": OPERATIONS_IDENTITY})
    result = {"schema": "hepta.rust-joint-gate.results.v2", "completed": False, "all_gates_succeeded": False, "steps": [], "source_commit": SOURCE_COMMIT}
    try:
        if git_output("rev-parse", "HEAD").decode().strip() != SOURCE_COMMIT or git_output("status", "--porcelain=v1", "-z"):
            raise ValueError("pre-gate Git identity changed")
        result["immediately_before_test"] = snapshot("immediately_before_test", require_frozen=True)
        TARGET.mkdir(exist_ok=False)
        if junit_report_path().exists():
            raise ValueError("JUnit file already existed before the unique test run")
        for label, argv in (
            ("tool_rustc", ["rustc", "--version", "--verbose"]),
            ("tool_cargo", ["cargo", "--version"]),
            ("tool_clippy", ["cargo", "clippy", "--version"]),
            ("tool_rustfmt", ["rustfmt", "--version"]),
            ("tool_just", ["just", "--version"]),
            ("tool_nextest", ["cargo-nextest", "--version"]),
        ):
            run_command(label, argv, SOURCE / "codex-rs")
        for label, expected in (("tool_rustc", "rustc 1.96.0 "), ("tool_cargo", "cargo 1.96.0 ")):
            if not (EVIDENCE / "commands" / f"{label}.stdout").read_text().startswith(expected):
                raise ValueError(f"actual pinned tool version differs: {label}")
        result["steps"].append(run_command("gate_01_test", ["just", "test", "--locked", "-p", "codex-hepta-bellman-operator"], SOURCE / "codex-rs", required=False))
        result["junit"] = retain_junit()
        cases = [case for row in result["junit"] for case in row.get("testcases", [])]
        result["required_tests_seen"] = {name: any(case["name"] == name or (case["name"] or "").endswith("::" + name) for case in cases) for name in REQUIRED_TESTS}
        result["after_test"] = snapshot("after_test")
        result["steps"].append(run_command("gate_02_fix", ["just", "fix", "-p", "codex-hepta-bellman-operator"], SOURCE / "codex-rs", required=False))
        result["after_fix"] = snapshot("after_fix")
        result["steps"].append(run_command("gate_03_fmt", ["just", "fmt", "--base", BASE_COMMIT], SOURCE / "codex-rs", required=False))
        result["after_fmt"] = snapshot("after_fmt")
        result["completed"] = True
        result["all_gates_succeeded"] = all(step["returncode"] == 0 for step in result["steps"]) and all(result["required_tests_seen"].values()) and result["after_test"]["git_status_bytes"] == 0 and not any(set(case["children"]) & {"failure", "error", "skipped"} for case in cases)
    except Exception as error:
        result["error"] = {"type": type(error).__name__, "message": str(error)}
    finally:
        result["resource_after"] = resources()
        write_json(EVIDENCE / "GATES_RESULT.json", result)
        print(json.dumps(result), flush=True)
    return 0 if result["all_gates_succeeded"] else 1


def collect():
    # Invoke only after the original process identity is authoritatively terminal.
    result = {"files": [{"path": str(path.relative_to(EVIDENCE)), **identity(path)} for path in sorted(EVIDENCE.rglob("*")) if path.is_file()]}
    write_json(TASK / "ARTIFACT_MANIFEST.json", result)
    archive = TASK / "RUST_GATE_ARTIFACTS.tar.xz"
    with tarfile.open(archive, "x:xz", preset=1) as bundle:
        bundle.add(EVIDENCE, arcname="evidence", recursive=True)
        bundle.add(TASK / "ARTIFACT_MANIFEST.json", arcname="ARTIFACT_MANIFEST.json")
    print(json.dumps({"archive": str(archive), **identity(archive), "file_count": len(result["files"])}), flush=True)
    return 0


def main():
    global OPERATIONS_IDENTITY
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("prepare", "gates", "collect"))
    parser.add_argument("--operations-commit", required=True)
    args = parser.parse_args()
    if len(args.operations_commit) != 40 or any(char not in "0123456789abcdef" for char in args.operations_commit):
        raise ValueError("operations commit must be exact lowercase Git SHA")
    root = Path(__file__).resolve().parents[len(Path(OPS_PATH).parts)]
    OPERATIONS_IDENTITY = {"commit": args.operations_commit, "files": []}
    for name in ("rust_gate_ops.py", "CONTRACT.json", "PLAN_ZH.md"):
        path = f"{OPS_PATH}/{name}"
        frozen = subprocess.check_output(["git", "show", f"{args.operations_commit}:{path}"], cwd=root)
        if (root / path).read_bytes() != frozen:
            raise ValueError(f"operations byte mismatch: {name}")
        OPERATIONS_IDENTITY["files"].append({"path": path, "bytes": len(frozen), "sha256": hashlib.sha256(frozen).hexdigest()})
    return {"prepare": prepare, "gates": gates, "collect": collect}[args.phase]()


if __name__ == "__main__":
    raise SystemExit(main())
