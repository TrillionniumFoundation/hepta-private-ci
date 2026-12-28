#!/usr/bin/env python3
"""Run only the frozen conformance gate or the fixed 96-invocation campaign."""

import argparse
import json
import os
from pathlib import Path
import platform
import re
import sys
import time
import traceback

from execution_support_v1 import actual_neuron_test_executable
from execution_support_v1 import checked_file
from execution_support_v1 import file_record
from execution_support_v1 import read_freeze
from execution_support_v1 import read_published_trial
from execution_support_v1 import retain_fresh_junit
from execution_support_v1 import retain_prior_junit
from execution_support_v1 import run_owned
from execution_support_v1 import sha256
from execution_support_v1 import verify_leaf
from execution_support_v1 import write_json_new


HERE = Path(__file__).resolve().parent
TEST_NAME = "memory_model::head_comparison::fixed_feature_head_comparison_trial_v1"


def environment(target):
    forbidden = {
        "RUSTFLAGS",
        "CARGO_ENCODED_RUSTFLAGS",
        "RUSTC_WRAPPER",
        "RUSTC_WORKSPACE_WRAPPER",
        "CARGO_BUILD_TARGET",
        "RUSTUP_TOOLCHAIN",
    }
    selected = [
        key
        for key, value in os.environ.items()
        if value
        and (
            key in forbidden
            or key.startswith("CARGO_PROFILE_")
            or key.startswith("NEXTEST_")
        )
    ]
    if selected:
        raise ValueError(f"unreviewed build or test environment names: {sorted(selected)}")
    return {
        "PATH": "/opt/homebrew/opt/rustup/bin:/opt/homebrew/bin:/Users/qianqi/.cargo/bin:/usr/bin:/bin:/usr/sbin:/sbin",
        "CARGO_BUILD_JOBS": "4",
        "CARGO_TARGET_DIR": str(target),
        "TMPDIR": "/private/tmp/hpr-f83",
        "PYTHONDONTWRITEBYTECODE": "1",
    }


def commands(work, leaf, plan):
    common = [
        "just", "--justfile", str(work / "justfile"), "test",
        "--manifest-path", str(leaf / "codex-rs/Cargo.toml"),
        "--locked", "--offline", "--release", "--lib",
    ]
    conformance = list(common)
    for package in plan["conformance_packages"]:
        conformance.extend(["-p", package])
    trial = [
        *common, "-p", "codex-hepta-neuron", "--run-ignored", "only",
        "--retries", "0", "--no-capture", "-E", f"test(={TEST_NAME})",
    ]
    return conformance, trial


def required_controls(leaf):
    selected = []
    names = [
        ("memory_model_tests.rs", "memory_model::tests::"),
        ("memory_head_edit_tests.rs", "memory_model::tests::edit_tests::"),
        ("weight_edit_tests.rs", "weight_edit::tests::"),
    ]
    for filename, prefix in names:
        text = (leaf / "codex-rs/hepta-neuron/src" / filename).read_text()
        selected.extend(
            prefix + name for name in re.findall(r"#\[test\]\s*fn\s+([A-Za-z0-9_]+)", text)
        )
    if len(selected) != 28:
        raise ValueError("original 28 API controls no longer match the frozen source")
    return selected


def conformance(freeze, freeze_sha, leaf, target, junit_store, output, plan, env):
    destination = output / "conformance-v1"
    destination.mkdir(exist_ok=False)
    argv, _ = commands(Path(freeze["worktree"]), leaf, plan)
    prior = retain_prior_junit(junit_store, destination, require_absent=True)
    required = required_controls(leaf)
    write_json_new(destination / "REQUIRED_ORIGINAL_CONTROLS.json", required)
    result = run_owned(
        argv, Path(freeze["worktree"]), env, destination / "command",
        plan["conformance_timeout_seconds"],
    )
    rows = retain_fresh_junit(
        junit_store, destination / "command", result["started_unix_ns"], prior
    )
    names = {row["name"] for row in rows if not row["failed"] and not row["skipped"]}
    failed = [row for row in rows if row["failed"]]
    missing = sorted(set(required) - names)
    receipt = {
        "source_freeze_sha256": freeze_sha,
        "command": result,
        "junit_passed": sum(not row["failed"] and not row["skipped"] for row in rows),
        "junit_failed": failed,
        "junit_skipped": [row for row in rows if row["skipped"]],
        "missing_original_controls": missing,
        "experiment_test_declared_ignored": {
            "name": TEST_NAME,
            "reason": "requires the separately reviewed fixed 96-invocation experiment protocol",
            "scope": "source declaration; any JUnit absence is not counted as a pass",
        },
        "experimental_trials_run_by_this_command": 0,
        "setup_cost_scope": "complete release build and original three-library conformance command",
    }
    write_json_new(destination / "CONFORMANCE_RECEIPT.json", receipt)
    if (result["exit_code"] != 0 or result["timed_out"] or failed or missing
            or not result["terminal_confirmed"] or not result["terminal_receipt_saved"]
            or result["infrastructure_errors"]):
        raise ValueError("conformance failed; original results retained, campaign not started")
    verify_leaf(freeze, leaf)
    executable = actual_neuron_test_executable(target)
    write_json_new(destination / "EXECUTABLE.json", executable)
    write_json_new(destination / "CONFORMANCE_ACCEPTED.json", {"source_freeze_sha256": freeze_sha})
    return receipt


def campaign(freeze_path, freeze_sha, freeze, leaf, target, junit_store, output, plan, env):
    conformance_dir = output / "conformance-v1"
    accepted = json.loads((conformance_dir / "CONFORMANCE_ACCEPTED.json").read_bytes())
    if accepted["source_freeze_sha256"] != freeze_sha:
        raise ValueError("conformance belongs to a different frozen source")
    executable = json.loads((conformance_dir / "EXECUTABLE.json").read_bytes())
    checked_file(executable["path"], executable)
    case_bytes = (HERE / "CASES_V1.json").read_bytes()
    case_sha = sha256(case_bytes)
    if case_sha != "d1b602bf27dba0a6a217499831684ed7539f61df05745531568e661e7a60cf76":
        raise ValueError("original literal fixture changed")
    cases = json.loads(case_bytes)
    case_ids = [case["id"] for case in cases["cases"]]
    if case_ids != [f"C{index:02}" for index in range(1, 9)]:
        raise ValueError("case identity or order changed")
    order = []
    for repetition in range(6):
        for index, case_id in enumerate(case_ids):
            arms = ("Q", "G") if (repetition + index) % 2 == 0 else ("G", "Q")
            for arm in arms:
                order.append(
                    {"ordinal": len(order) + 1, "case_id": case_id, "arm": arm,
                     "repetition": repetition}
                )
    if len(order) != 96:
        raise ValueError("fixed campaign count mismatch")
    destination = output / "campaign-v1"
    destination.mkdir(exist_ok=False)
    _, argv = commands(Path(freeze["worktree"]), leaf, plan)
    started = time.monotonic_ns()
    controller_started = time.process_time_ns()
    completed = []
    failure = None
    try:
        write_json_new(destination / "ORDER_V1.json", order)
        write_json_new(
            destination / "CAMPAIGN_START.json",
            {
                "source_freeze_sha256": freeze_sha,
                "source_freeze_file": file_record(freeze_path),
                "executable": executable,
                "argv": argv,
                "platform": platform.platform(),
                "python": sys.version,
                "cpu_count": os.cpu_count(),
                "load_average": os.getloadavg(),
                "planned_invocations": 96,
                "same_process_feature_cache_between_trials": False,
                "automatic_retry": False,
            },
        )
        for trial in order:
            name = (
                f"trial-{trial['ordinal']:03}-r{trial['repetition']}-"
                f"{trial['case_id']}-{trial['arm']}"
            )
            current = destination / name
            current.mkdir(exist_ok=False)
            write_json_new(current / "TRIAL_IDENTITY.json", trial)
            overrides = {
                **env,
                "HEPTA_HEAD_COMPARE_CASE": trial["case_id"],
                "HEPTA_HEAD_COMPARE_ARM": trial["arm"],
                "HEPTA_HEAD_COMPARE_REPETITION": str(trial["repetition"]),
                "HEPTA_HEAD_COMPARE_OUTPUT": str(current / "result.json"),
            }
            prior = retain_prior_junit(junit_store, current, require_absent=False)
            result = run_owned(
                argv, Path(freeze["worktree"]), overrides, current / "command",
                plan["trial_timeout_seconds"],
            )
            rows = retain_fresh_junit(
                junit_store, current / "command", result["started_unix_ns"], prior
            )
            if (
                result["exit_code"] != 0 or result["timed_out"]
                or not result["terminal_confirmed"] or not result["terminal_receipt_saved"]
                or result["infrastructure_errors"]
                or len(rows) != 1 or rows[0]["name"] != TEST_NAME
                or rows[0]["failed"] or rows[0]["skipped"]
            ):
                raise ValueError(f"original owned trial command failed: {name}")
            report, publication = read_published_trial(
                current,
                {key: trial[key] for key in ("case_id", "arm", "repetition")},
                executable, case_sha,
            )
            observation = {
                **trial,
                "directory": str(current),
                "report": file_record(current / "result.json"),
                "publication": publication,
                "command_receipt": file_record(current / "command/command.finish.json"),
                "accepted": report["accepted"],
                "terminal": report["terminal"],
                "failure_stage": report.get("failure_stage"),
                "failure": report.get("failure"),
            }
            write_json_new(current / "OBSERVATION.json", observation)
            completed.append(observation)
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error),
                   "traceback": "".join(traceback.format_exception(error))}
    bindings_unchanged = False
    try:
        read_freeze(freeze_path, freeze_sha)
        verify_leaf(freeze, leaf)
        checked_file(executable["path"], executable)
        bindings_unchanged = True
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error), "earlier": failure,
                   "traceback": "".join(traceback.format_exception(error))}
    receipt = {
        "source_freeze_sha256": freeze_sha,
        "completed_observations": completed,
        "completed_count": len(completed),
        "uncompleted_order_entries": order[len(completed):],
        "failure": failure,
        "source_leaf_executable_unchanged": bindings_unchanged,
        "campaign_loop_controller_wall_ns": time.monotonic_ns() - started,
        "campaign_loop_controller_own_cpu_ns": time.process_time_ns() - controller_started,
        "controller_scope": "from before CAMPAIGN_START publication through final binding checks; initial preflight and final finish serialization are outside this interval; child CPU separate",
        "all_96_complete": len(completed) == 96 and failure is None and bindings_unchanged,
    }
    try:
        write_json_new(destination / "CAMPAIGN_FINISH.json", receipt)
    except BaseException as error:
        receipt["all_96_complete"] = False
        print(json.dumps({"campaign_finish_unpublished": receipt,
                          "publication_error": "".join(traceback.format_exception(error))}),
              file=sys.stderr, flush=True)
        raise
    if not receipt["all_96_complete"]:
        raise ValueError("incomplete campaign retained; no retry or successful-only replacement")
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--mode", choices=["conformance", "campaign"], required=True)
    args = parser.parse_args()
    if not args.evidence_root.is_absolute():
        raise ValueError("absolute owned evidence root required")
    freeze = read_freeze(args.freeze, args.freeze_sha256)
    leaf = args.evidence_root / "leaf-v1"
    target = args.evidence_root / "target-v1"
    # Nextest default store belongs to its workspace, not CARGO_TARGET_DIR.
    junit_store = leaf / "codex-rs/target"
    verify_leaf(freeze, leaf)
    plan = json.loads((HERE / "EXECUTION_PLAN_V1.json").read_bytes())
    env = environment(target)
    if args.mode == "conformance":
        value = conformance(
            freeze, args.freeze_sha256, leaf, target, junit_store, args.evidence_root, plan, env
        )
    else:
        value = campaign(
            args.freeze, args.freeze_sha256, freeze, leaf, target, junit_store,
            args.evidence_root, plan, env,
        )
    print(json.dumps(value, sort_keys=True))


if __name__ == "__main__":
    main()
