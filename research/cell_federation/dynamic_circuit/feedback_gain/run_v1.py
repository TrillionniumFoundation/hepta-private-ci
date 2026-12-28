#!/usr/bin/env python3
"""Execute one source-bound actual hepta-neuron feedback-gain extraction gate."""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys
import traceback

from collect_v1 import collect_originals, first_attempt, verify_calls


def load_frozen_helper(freeze):
    directory = Path(freeze["helper_directory"])
    for row in freeze["reused_files"]:
        raw = Path(row["snapshot"]).read_bytes()
        if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError("reused source changed")
    sys.path.insert(0, str(directory))
    support = importlib.import_module("execution_support_v1")
    if Path(support.__file__).resolve() != (directory / "execution_support_v1.py").resolve():
        raise ValueError("unexpected helper import")
    return support


def environment(target):
    forbidden = {"RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER",
                 "RUSTC_WORKSPACE_WRAPPER", "CARGO_BUILD_TARGET", "RUSTUP_TOOLCHAIN"}
    present = [key for key, value in os.environ.items() if value and
               (key in forbidden or key.startswith("CARGO_PROFILE_") or key.startswith("NEXTEST_"))]
    if present:
        raise ValueError("unreviewed environment names: " + repr(sorted(present)))
    return {"PATH": "/opt/homebrew/opt/rustup/bin:/opt/homebrew/bin:/Users/qianqi/.cargo/bin:/usr/bin:/bin:/usr/sbin:/sbin",
            "CARGO_BUILD_JOBS": "4", "CARGO_TARGET_DIR": str(target),
            "TMPDIR": "/private/tmp/hpr-f83", "PYTHONDONTWRITEBYTECODE": "1"}


def main():
    if sys.flags.optimize != 0:
        raise ValueError("Python optimization must be disabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--evidence-root", type=Path, required=True)
    args = parser.parse_args()
    raw = args.freeze.read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.freeze_sha256:
        raise ValueError("freeze differs")
    initial = json.loads(raw)
    support = load_frozen_helper(initial)
    freeze = support.read_freeze(args.freeze, args.freeze_sha256)
    work = Path(freeze["worktree"])
    evidence = args.evidence_root
    if str(evidence) != freeze["evidence_root"] or not evidence.is_absolute():
        raise ValueError("registered evidence root differs")
    leaf = evidence / "leaf-v1"
    support.verify_leaf(freeze, leaf)
    ambient = {"XDG_CONFIG_HOME": os.environ.get("XDG_CONFIG_HOME"), "user_home_path": str(Path.home())}
    if ambient != freeze["ambient_config"]:
        raise ValueError("ambient user-config path changed")
    for path in freeze["required_absent_user_configs"]:
        if Path(path).exists() or Path(path).is_symlink():
            raise ValueError("unreviewed user nextest config appeared")
    protocol = json.loads(support.checked_file(work / freeze["protocol"]["path"], freeze["protocol"]))
    gate = evidence / "gate-v1"
    gate.mkdir()
    result = {"accepted": False, "source_freeze_sha256": args.freeze_sha256,
              "new_model_calls_in_registered_controls": 0, "new_hia_calls": 0,
              "new_live_feedback_trajectories": 0, "new_risk_operations": 0,
              "extra_outer_invocations": 0, "actual_method_totals": None,
              "unobserved_tail_calls": None}
    try:
        target = evidence / "target-v1"
        if target.exists():
            raise ValueError("fresh target required")
        env = environment(target)
        argv = freeze["gate_argv"]
        support.write_json_new(gate / "START.json", {
            "argv": argv, "env_overrides": env, "source_freeze_sha256": args.freeze_sha256,
            "stock_nextest_retry_limit": 1, "first_attempt_expected": protocol["first_attempt_expected"],
            "cost_scope": "whole owned scoped build/test command; nested call records are not additive time"})
        junit_store = leaf / "codex-rs/target"
        prior = support.retain_prior_junit(junit_store, gate, require_absent=True)
        command = support.run_owned(argv, work, env, gate / "command", protocol["gate_deadline_seconds"])
        result["command"] = command
        # Raw prefixes are retained even when JUnit is absent or later refuses.
        markers, streams = collect_originals(command, gate / "command", support)
        result["observed_call_records"] = len(markers["calls"])
        result["observed_completed_summaries"] = len(markers["summaries"])
        support.retain_fresh_junit(junit_store, gate / "command", command["started_unix_ns"], prior)
        binding = json.loads((gate / "command/JUNIT_BINDING.json").read_bytes())
        junit = support.checked_file(gate / "command/junit.xml", binding["current"])
        attempts = first_attempt(junit, streams, protocol)
        support.write_json_new(gate / "FIRST_ATTEMPT_EVIDENCE.json", attempts)
        if not attempts["accepted"]:
            raise ValueError("first-attempt native qualification refused")
        if (command["exit_code"] != 0 or command["timed_out"] or not command["terminal_confirmed"]
                or not command["terminal_receipt_saved"] or command["infrastructure_errors"]):
            raise ValueError("owned native gate did not complete successfully")
        checked = verify_calls(markers, protocol)
        support.write_json_new(gate / "ACTUAL_NUMERICAL_CALLS.json", checked)
        result["actual_method_totals"] = checked["totals"]
        result["unobserved_tail_calls"] = 0
        support.read_freeze(args.freeze, args.freeze_sha256)
        support.verify_leaf(freeze, leaf)
        executable = support.actual_neuron_test_executable(target)
        support.write_bytes_new(gate / "tested-neuron-binary", support.checked_file(executable["path"], executable))
        result["tested_executable"] = executable
        result["retained_executable"] = support.file_record(gate / "tested-neuron-binary")
        result["accepted"] = True
    except BaseException as error:
        result["error"] = {"type": type(error).__name__, "message": str(error),
                           "traceback": "".join(traceback.format_exception(error))}
        print(result["error"]["traceback"], file=sys.stderr, flush=True)
    finally:
        try:
            support.read_freeze(args.freeze, args.freeze_sha256)
            support.verify_leaf(freeze, leaf)
            load_frozen_helper(freeze)
            result["sources_and_leaf_unchanged"] = True
        except BaseException as error:
            result["sources_and_leaf_unchanged"] = False
            result["actual_method_totals"] = None
            result["unobserved_tail_calls"] = None
            result["source_after_error"] = "".join(traceback.format_exception(error))
            result["accepted"] = False
        support.write_json_new(gate / "FINISH.json", result)
    print(json.dumps({"accepted": result["accepted"], "actual_method_totals": result["actual_method_totals"],
                      "error": result.get("error")}, sort_keys=True))
    if not result["accepted"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
