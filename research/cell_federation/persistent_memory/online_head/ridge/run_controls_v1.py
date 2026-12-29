#!/usr/bin/env python3
"""Run one frozen scoped gate, including twelve finite ridge controls."""

import argparse
import json
import os
from pathlib import Path
import platform
import re
import sys
import traceback

from execution_support_v1 import actual_neuron_test_executable
from execution_support_v1 import checked_file
from execution_support_v1 import file_record
from execution_support_v1 import read_freeze
from execution_support_v1 import retain_fresh_junit
from execution_support_v1 import retain_prior_junit
from execution_support_v1 import run_owned
from execution_support_v1 import verify_leaf
from execution_support_v1 import write_bytes_new
from execution_support_v1 import write_json_new


def environment(target):
    forbidden = {"RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER",
                 "RUSTC_WORKSPACE_WRAPPER", "CARGO_BUILD_TARGET", "RUSTUP_TOOLCHAIN"}
    selected = [key for key, value in os.environ.items() if value and
                (key in forbidden or key.startswith("CARGO_PROFILE_") or key.startswith("NEXTEST_"))]
    if selected:
        raise ValueError(f"unreviewed environment names: {sorted(selected)}")
    return {
        "PATH": "/opt/homebrew/opt/rustup/bin:/opt/homebrew/bin:/Users/qianqi/.cargo/bin:/usr/bin:/bin:/usr/sbin:/sbin",
        "CARGO_BUILD_JOBS": "4", "CARGO_TARGET_DIR": str(target),
        "TMPDIR": "/private/tmp/hpr-f83", "PYTHONDONTWRITEBYTECODE": "1",
    }


def required_controls(leaf):
    root = leaf / "codex-rs/hepta-neuron/src"
    groups = [
        ("memory_model_tests.rs", "memory_model::tests::"),
        ("memory_head_edit_tests.rs", "memory_model::tests::edit_tests::"),
        ("weight_edit_tests.rs", "weight_edit::tests::"),
        ("memory_ridge_lifecycle_tests.rs", "memory_model::ridge::tests::lifecycle::"),
        ("memory_ridge_proposal_tests.rs", "memory_model::ridge::tests::proposal::"),
    ]
    result = []
    for index, (name, prefix) in enumerate(groups):
        methods = re.findall(r"#\[test\]\s*fn\s+([A-Za-z0-9_]+)", (root / name).read_text())
        result.extend(prefix + method for method in methods)
        if index == 2 and len(result) != 28:
            raise ValueError("original 28 controls changed")
    if len(result) != 40:
        raise ValueError("expected original 28 and new 12 controls")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--evidence-root", type=Path, required=True)
    args = parser.parse_args()
    if not args.evidence_root.is_absolute():
        raise ValueError("absolute owned evidence root required")
    freeze = read_freeze(args.freeze, args.freeze_sha256)
    work = Path(freeze["worktree"])
    leaf = args.evidence_root / "leaf-v1"
    target = args.evidence_root / "target-v1"
    junit_store = leaf / "codex-rs/target"
    verify_leaf(freeze, leaf)
    destination = args.evidence_root / "gate-v1"
    destination.mkdir(exist_ok=False)
    result = {"source_freeze_sha256": args.freeze_sha256, "accepted": False,
              "automatic_extra_invocations": 0, "new_production_permissions": False}
    failure = None
    try:
        required = required_controls(leaf)
        env = environment(target)
        argv = ["just", "--justfile", str(work / "justfile"), "test", "--manifest-path",
                str(leaf / "codex-rs/Cargo.toml"), "--locked", "--offline", "--release",
                "--lib", "-p", "codex-hepta-neuron", "--success-output", "immediate"]
        write_json_new(destination / "GATE_START.json", {
            "source_freeze_sha256": args.freeze_sha256, "argv": argv, "env_overrides": env,
            "junit_store": str(junit_store), "platform": platform.platform(),
            "python": sys.version, "cpu_count": os.cpu_count(), "load_average": os.getloadavg(),
            "cost_scope": "whole owned scoped build/test invocation, including refusals and original regressions",
            "required_controls": required, "stock_nextest_retry_policy_unchanged": True,
        })
        prior = retain_prior_junit(junit_store, destination, require_absent=True)
        command = run_owned(argv, work, env, destination / "command", 1200)
        result["command"] = command
        cases = retain_fresh_junit(junit_store, destination / "command", command["started_unix_ns"], prior)
        result["junit_passed"] = sum(not row["failed"] and not row["skipped"] for row in cases)
        result["junit_failed"] = [row for row in cases if row["failed"]]
        result["junit_skipped"] = [row for row in cases if row["skipped"]]
        passed = {row["name"] for row in cases if not row["failed"] and not row["skipped"]}
        result["missing_required_controls"] = sorted(set(required) - passed)
        prefix = "HEPTA_MEMORY_RIDGE_CONTROL_V1 "
        observed = []
        for stream in ("stdout", "stderr"):
            original = checked_file(destination / "command" / (stream + ".log"), command[stream])
            for line_number, line in enumerate(original.decode().splitlines(), 1):
                if line.startswith(prefix):
                    row = json.loads(line[len(prefix):])
                    row["capture"] = {"stream": stream, "line_number": line_number}
                    observed.append(row)
        write_json_new(destination / "ACTUAL_CONTROL_OUTPUT.json", observed)
        result["actual_control_ids"] = [row["control"] for row in observed]
        for row in observed:
            if row["trace"]["control"] != row["control"]:
                raise ValueError("call trace belongs to another control")
            for counts in row["trace"]["counts"].values():
                if counts["entered"] != counts["completed"] + counts["refused_or_unwound"]:
                    raise ValueError("actual call trace has an unclosed entry")
        actual = {row["control"]: row["trace"]["counts"] for row in observed}
        if (actual.get("C01", {}).get("full_predict", {}).get("completed") != 2
                or actual.get("C02", {}).get("hidden_features", {}).get("completed") != 2
                or actual.get("C07", {}).get("hidden_features", {}).get("completed") != 1
                or actual.get("C07", {}).get("ridge_solve", {}).get("entered") != 0):
            raise ValueError("actual fixed model-call scope differs from registration")
        if sorted(result["actual_control_ids"]) != [f"C{index:02}" for index in range(1, 13)]:
            raise ValueError("expected exactly one completed output for every frozen ridge control")
        if (command["exit_code"] != 0 or command["timed_out"] or not command["terminal_confirmed"]
                or not command["terminal_receipt_saved"] or command["infrastructure_errors"]
                or result["junit_failed"] or result["missing_required_controls"]):
            raise ValueError("actual scoped gate failed; original results retained")
        verify_leaf(freeze, leaf)
        executable = actual_neuron_test_executable(target)
        data = checked_file(executable["path"], executable)
        write_bytes_new(destination / "tested-neuron-binary", data)
        result["executable"] = executable
        result["retained_executable"] = file_record(destination / "tested-neuron-binary")
        result["accepted"] = True
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error),
                   "traceback": "".join(traceback.format_exception(error))}
        print(failure["traceback"], file=sys.stderr, flush=True)
    finally:
        result["collection_failure"] = failure
        try:
            verify_leaf(freeze, leaf)
            result["leaf_unchanged_after_invocation"] = True
        except BaseException as error:
            result["leaf_unchanged_after_invocation"] = False
            result["leaf_verification_failure"] = "".join(traceback.format_exception(error))
            result["accepted"] = False
        write_json_new(destination / "CONTROL_FINISH.json", result)
    print(json.dumps({"accepted": result["accepted"], "junit_passed": result.get("junit_passed"),
                      "actual_controls": result.get("actual_control_ids"), "failure": failure}, sort_keys=True))
    if not result["accepted"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
