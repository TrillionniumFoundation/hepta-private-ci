#!/usr/bin/env python3
"""Bounded exact-source Ubuntu qualification; never publishes or commits code."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import subprocess
import sys
import time

import hepta_ci_exec as execution

REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
BRANCH = "refs/heads/research/decentralized-cell-continual-20261229-b949"
# Last completed native test/fix/fmt seal, not an arbitrary formatter baseline.
FORMAT_BASE = "a1aeb3e753f6ee8e2054cd3b082c493fb7c4a73b"
REQUEST = (
    "research/decentralized_cell_continual_20261229_b949/"
    "integration_20261230/UBUNTU_QUALIFICATION_REQUEST.json"
)
TOTAL_SECONDS = 110 * 60


def plan(binary):
    return [
        ("01-semantic-publication", [
            "just", "test", "--locked", "-p", "codex-hepta-agentd",
            "--test", "cell_head_semantics",
            "--test", "cell_head_publication",
            "--test", "cell_head_campaign_publication",
        ], 1),
        ("02-neuron", ["just", "test", "--locked", "-p", "codex-hepta-neuron"], 1),
        ("03-artifacts", [
            "just", "test", "--locked", "-p", "codex-hepta-learning-artifacts",
            "--success-output", "final",
        ], 1),
        ("04-agentd-lib", [
            "just", "test", "--locked", "-p", "codex-hepta-agentd", "--lib",
        ], 1),
        ("05-cli-build", [
            "cargo", "build", "--locked", "-p", "codex-cli", "--bin", "codex",
        ], 0),
        ("06-native-trajectory-replay", [
            "env", f"HEPTA_COGNITIVE_TEST_CODEX_EXE={binary}",
            "just", "test", "--locked", "-p", "codex-hepta-agentd",
            "--test", "cell_head_native_trajectory",
            "--test", "native_turn_replay",
            "--test", "native_replay_cell_head",
            "--test", "native_q24_encoder",
            "--test", "native_public_mcp_projection", "--test-threads=1",
        ], 18),
        ("07-worker-capture", [
            "just", "test", "--locked", "-p", "codex-hepta-infer-worker-host",
            "--lib", "native_app_server::tests::capture_tests", "--test-threads=1",
        ], 6),
    ]


def require_context(environment, system):
    if (
        system != "linux"
        or environment.get("RUNNER_ENVIRONMENT") != "github-hosted"
        or environment.get("RUNNER_OS") != "Linux"
        or environment.get("GITHUB_REPOSITORY") != REPOSITORY
        or environment.get("GITHUB_REF") != BRANCH
        or environment.get("GITHUB_EVENT_NAME") != "push"
    ):
        raise ValueError("only the explicit research-branch hosted Linux push is admitted")
    source = environment.get("GITHUB_SHA", "")
    if re.fullmatch(r"[0-9a-f]{40}", source) is None:
        raise ValueError("GITHUB_SHA must be an exact commit")
    if (
        environment.get("SOURCE_SHA") != source
        or environment.get("TESTED_SHA") != source
        or environment.get("HEPTA_CI_LANE") != "source-head"
    ):
        raise ValueError("source-head execution identity mismatch")
    return source


def write_json(path, value, exclusive=False):
    text = json.dumps(value, indent=2, sort_keys=True) + "\n"
    if exclusive:
        with path.open("x", encoding="utf-8") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
    else:
        pending = path.with_suffix(path.suffix + ".pending")
        with pending.open("w", encoding="utf-8") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        pending.replace(path)


def read_json(path):
    if path.stat().st_size > 1024 * 1024:
        raise ValueError(f"oversized evidence record: {path.name}")
    return json.loads(path.read_text(encoding="utf-8"))


def file_identity(path):
    info = path.stat()
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return {"bytes": info.st_size, "sha256": digest.hexdigest()}


def binary_identity(path):
    before = path.lstat()
    if (
        not stat.S_ISREG(before.st_mode) or before.st_size == 0
        or not os.access(path, os.X_OK)
    ):
        raise ValueError("same-source CLI is not a regular executable")
    value = file_identity(path)
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_mode")
    if any(getattr(before, key) != getattr(after, key) for key in fields):
        raise ValueError("CLI changed while its identity was read")
    return {
        "path": str(path), **value, "device": after.st_dev,
        "inode": after.st_ino, "mtime_ns": after.st_mtime_ns,
    }


def observed_binary(path):
    try:
        return binary_identity(path)
    except (OSError, ValueError) as error:
        return {"error": str(error)}


def remaining_seconds(started, now):
    if not all(math.isfinite(value) for value in (started, now)) or now < started:
        raise ValueError("invalid monotonic qualification clock")
    return max(0.0, TOTAL_SECONDS - (now - started))


def passed(record, stage, frozen):
    _, command, minimum = stage
    if not isinstance(record, dict) or any(
        type(record.get(key)) is not int or record[key] < 0
        for key in ("observed_passed_tests", "observed_failed_tests")
    ):
        return False
    return (
        record.get("status") == "passed"
        and record.get("exit_code") == 0
        and record.get("command_exit_code") == 0
        and record.get("command") == command
        and record.get("minimum_tests") == minimum
        and record.get("observed_passed_tests", 0) >= minimum
        and record.get("observed_failed_tests", 0) == 0
        and record.get("timed_out") is False
        and record.get("output_limit_exceeded") is False
        and record.get("source_sha") == frozen["commit"]
        and record.get("tested_sha") == frozen["commit"]
        and record.get("before") == frozen
        and record.get("after") == frozen
    )


def may_postprocess(stages, admitted):
    return bool(stages) and all(admitted.get(stage[0]) is True for stage in stages)


def paths(output, environment):
    root = Path(execution.git("rev-parse", "--show-toplevel")).resolve()
    output = output.resolve()
    target = Path(environment["CARGO_TARGET_DIR"]).resolve()
    if output.is_relative_to(root) or target.is_relative_to(root):
        raise ValueError("evidence and Cargo target must be outside the source checkout")
    output.mkdir(parents=True, exist_ok=True)
    return root, output, target / "debug" / "codex"


def initialize(output, environment):
    source = require_context(environment, sys.platform)
    root, output, binary = paths(output, environment)
    frozen = execution.identity()
    if frozen["dirty"] or frozen["commit"] != source:
        raise ValueError("initial checkout is not the clean event source")
    locks = {
        name: file_identity(root / name)
        for name in ("codex-rs/Cargo.lock", "MODULE.bazel.lock")
    }
    try:
        request_blob = execution.git("rev-parse", f"HEAD:{REQUEST}")
    except subprocess.CalledProcessError:
        request_blob = None  # A workflow-file change is also an explicit trigger.
    value = {
        "schema": "hepta.cell-ubuntu-qualification.v1",
        "status": "initialized",
        "started_monotonic": time.monotonic(),
        "total_seconds": TOTAL_SECONDS,
        "source": frozen,
        "locks": locks,
        "request_blob": request_blob,
        "request_content_is_not_executed": True,
        "format_base": FORMAT_BASE,
        "run_id": environment.get("GITHUB_RUN_ID"),
        "run_attempt": environment.get("GITHUB_RUN_ATTEMPT"),
        "job": environment.get("GITHUB_JOB"),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "cpu_count": os.cpu_count(),
        "python": sys.version,
        "binary": str(binary),
        "stages": [
            {"name": name, "command": command, "minimum_tests": minimum}
            for name, command, minimum in plan(binary)
        ],
    }
    write_json(output / "SOURCE.json", value, exclusive=True)
    return value


def blocked(output, stage, reason):
    name, command, minimum = stage
    record = {
        "status": "not_started", "reason": reason,
        "command": command, "minimum_tests": minimum,
    }
    write_json(output / f"{name}.json", record, exclusive=True)
    return record


def postprocess(output, name, command, state):
    seconds = remaining_seconds(state["started_monotonic"], time.monotonic())
    if seconds <= 0:
        return blocked(output, (name, command, 0), "qualification_budget_exhausted")
    record = {
        "command": command, "status": "running",
        "before": execution.identity(), "mutating_postprocess": True,
        "tested_source": state["source"],
    }
    path = output / f"{name}.json"
    write_json(path, record, exclusive=True)
    result = execution.execute_logged(
        command, output / f"{name}.log", timeout_seconds=seconds,
    )
    record.update(result)
    record["after"] = execution.identity()
    record["status"] = (
        "passed" if result["returncode"] == 0
        and not result["timed_out"] and not result["output_limit_exceeded"]
        and record["after"]["commit"] == state["source"]["commit"]
        else "failed"
    )
    write_json(path, record)
    return record


def run(output, environment):
    require_context(environment, sys.platform)
    root, output, binary = paths(output, environment)
    state = read_json(output / "SOURCE.json")
    if state["source"] != execution.identity():
        raise ValueError("checkout changed after qualification initialization")
    os.chdir(root / "codex-rs")
    versions = {}
    for label, command in (
        ("rustc", ["rustc", "-vV"]), ("cargo", ["cargo", "--version"]),
        ("just", ["just", "--version"]), ("nextest", ["cargo", "nextest", "--version"]),
        ("uv", ["uv", "--version"]),
    ):
        versions[label] = subprocess.check_output(command, text=True).strip()
    write_json(output / "TOOLS.json", versions, exclusive=True)
    stages = plan(binary)
    junit = Path(environment["CARGO_TARGET_DIR"]) / "nextest" / "local" / "junit.xml"
    admitted = {}
    retained_binary = None
    for stage in stages:
        name, command, minimum = stage
        seconds = remaining_seconds(state["started_monotonic"], time.monotonic())
        reason = None
        if seconds <= 0:
            reason = "qualification_budget_exhausted"
        elif name == "06-native-trajectory-replay":
            if not admitted.get("05-cli-build") or retained_binary is None:
                reason = "same_source_cli_build_not_admitted"
            elif observed_binary(binary) != retained_binary:
                reason = "same_source_cli_changed_before_use"
        if reason:
            blocked(output, stage, reason)
            admitted[name] = False
            continue
        print(json.dumps({
            "stage": name, "status": "starting", "command": command,
            "remaining_seconds": seconds,
        }), flush=True)
        if minimum:
            # Do not relabel an earlier report after a later compilation fails.
            junit.unlink(missing_ok=True)
        execution.run(
            output / f"{name}.json", command,
            minimum_tests=minimum, timeout_seconds=seconds,
        )
        if minimum and junit.is_file():
            shutil.copyfile(junit, output / f"{name}.junit.xml")
        record = read_json(output / f"{name}.json")
        admitted[name] = passed(record, stage, state["source"])
        if name == "05-cli-build" and admitted[name]:
            retained_binary = observed_binary(binary)
            if "error" in retained_binary:
                admitted[name] = False
            write_json(output / "CLI_BINARY.json", {
                "status": "admitted" if admitted[name] else "failed",
                "source": state["source"],
                "cargo_lock": state["locks"]["codex-rs/Cargo.lock"],
                "binary": retained_binary,
            }, exclusive=True)
        if name == "06-native-trajectory-replay":
            observed = observed_binary(binary)
            unchanged = observed == retained_binary
            write_json(output / "CLI_AFTER_NATIVE.json", {
                "unchanged": unchanged, "binary": observed,
            }, exclusive=True)
            admitted[name] = admitted[name] and unchanged
        if record.get("status") == "interrupted":
            break
    post = {}
    if may_postprocess(stages, admitted):
        post["fix"] = postprocess(output, "08-fix", [
            "just", "fix", "--locked",
            "-p", "codex-hepta-agentd", "-p", "codex-hepta-neuron",
            "-p", "codex-hepta-learning-artifacts",
            "-p", "codex-hepta-infer-worker-host",
        ], state)
        post["fmt"] = postprocess(output, "09-fmt", [
            "just", "fmt", "--base", FORMAT_BASE,
        ], state)
    else:
        write_json(output / "POSTPROCESS_NOT_STARTED.json", {
            "status": "not_started", "reason": "all_native_stages_must_pass",
        }, exclusive=True)
    write_json(output / "ADMISSIONS.json", {
        "native_stages": admitted,
        "postprocess": {name: record["status"] for name, record in post.items()},
        "no_tests_after_fix_or_fmt": True,
    }, exclusive=True)
    return collect(output, environment, successful_run=True)


def collect(output, environment, successful_run=False):
    root, output, _ = paths(output, environment)
    summary_path = output / "SUMMARY.json"
    if summary_path.exists():
        return 0 if read_json(summary_path).get("status") == "passed" else 1
    state_path = output / "SOURCE.json"
    if not state_path.exists():
        write_json(summary_path, {"status": "not_started", "reason": "no_source_record"})
        return 1
    state = read_json(state_path)
    records = {}
    for stage in state["stages"]:
        path = output / f"{stage['name']}.json"
        try:
            records[stage["name"]] = read_json(path) if path.exists() else {
                "status": "not_started", "reason": "no_dispatch_record",
            }
        except (OSError, ValueError) as error:
            records[stage["name"]] = {"status": "unreadable", "error": str(error)}
    admissions_path = output / "ADMISSIONS.json"
    admissions = read_json(admissions_path) if admissions_path.exists() else {}
    after = execution.identity()
    locks = {name: file_identity(root / name) for name in state["locks"]}
    patch = subprocess.check_output(
        ["git", "diff", "--binary", "--full-index", "HEAD"], cwd=root,
    )
    (output / "POSTPROCESS.patch").write_bytes(patch)
    diff_stat = subprocess.check_output(
        ["git", "diff", "--stat", "HEAD"], cwd=root, text=True,
    )
    (output / "POSTPROCESS.stat").write_text(diff_stat, encoding="utf-8")
    names = subprocess.check_output(
        ["git", "diff", "--name-only", "-z", "HEAD"], cwd=root,
    ).split(b"\0")
    changed = {}
    for raw in filter(None, names):
        name = os.fsdecode(raw)
        path = root / name
        changed[name] = file_identity(path) if path.is_file() else {"exists": False}
    untracked = [
        os.fsdecode(raw) for raw in subprocess.check_output(
            ["git", "ls-files", "--others", "--exclude-standard", "-z"], cwd=root,
        ).split(b"\0") if raw
    ]
    all_admitted = all(
        admissions.get("native_stages", {}).get(stage["name"]) is True
        for stage in state["stages"]
    )
    finished_post = admissions.get("postprocess") == {"fix": "passed", "fmt": "passed"}
    passed_all = (
        successful_run and all_admitted and finished_post and not untracked
        and after["commit"] == state["source"]["commit"] and locks == state["locks"]
    )
    summary = {
        "status": "passed" if passed_all else "failed_or_incomplete",
        "tested_source": state["source"], "after_head_identity": after,
        "locks_before": state["locks"], "locks_after": locks,
        "stages": records, "admissions": admissions,
        "derivative_identity": {
            "base_commit": state["source"]["commit"],
            "base_tree": state["source"]["tree"],
            "patch": file_identity(output / "POSTPROCESS.patch"),
            "changed_files": changed, "untracked_files": untracked,
        },
        "postprocess_changes_retested": False,
        "no_automatic_git_commit_or_push": True,
        "independent_linux_result_not_a_mac_job_receipt": True,
        "setup_outcomes": environment.get("HEPTA_QUALIFICATION_SETUP_OUTCOMES", ""),
    }
    write_json(summary_path, summary)
    print(json.dumps(summary, sort_keys=True), flush=True)
    return 0 if passed_all else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("initialize", "run", "collect"))
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.mode == "initialize":
            initialize(args.output_dir, dict(os.environ))
            return 0
        if args.mode == "run":
            return run(args.output_dir, dict(os.environ))
        collect(args.output_dir, dict(os.environ))
        return 0  # Collection is not a qualification success claim.
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print(f"qualification {args.mode} failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
