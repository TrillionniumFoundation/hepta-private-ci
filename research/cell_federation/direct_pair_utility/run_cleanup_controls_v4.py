"""Execute only the fixed cleanup successor controls; V3's failure stays immutable."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import sys
import unittest

from run_controls_v1 import RetainedResult, source_readback, write

ROOT = Path(__file__).resolve().parents[3]
C_NAMES = (
    "test_C01_signal_error_keeps_primary_and_still_records_wait",
    "test_C02_interrupted_wait_records_interruption_before_same_child_result",
    "test_C03_missing_child_result_quarantines_handle_and_blocks_new_launch",
    "test_C04_complete_cleanup_frame_with_lost_ack_stays_uncertain",
    "test_C05_request_write_error_does_not_skip_signal_wait_or_final_record",
    "test_C06_already_reaped_handle_never_reuses_its_pid",
    "test_C07_actual_normal_collector_retains_real_wait4_and_cleanup",
)
D08 = "test_D08_missing_wait4_is_not_complete_cost"
V3_RESULT_SHA256 = "07fcc52801b9cd8ce908fbb56d5d0d00de6185fcf2c363c92df092007d003198"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--build-receipt", type=Path, required=True)
    parser.add_argument("--v3-result", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if os.name != "posix":
        raise ValueError("actual owned process composition is Unix-only")
    inventory_raw = args.inventory.read_bytes()
    inventory = json.loads(inventory_raw)
    before = source_readback(inventory)
    prior_raw = args.v3_result.read_bytes()
    if sha256(prior_raw).hexdigest() != V3_RESULT_SHA256:
        raise ValueError("original V3 15-pass/one-error result must remain unchanged")
    prior = json.loads(prior_raw)
    if prior["tests_run"] != 16 or prior["success"] or len(prior["errors"]) != 1:
        raise ValueError("this successor cannot replace the original campaign outcome")
    build_raw = args.build_receipt.read_bytes()
    built = json.loads(build_raw)
    if (built["schema"] != "hepta-direct-pair-native-build-v1" or built["exit_code"] != 0
            or built["source_inventory_sha256"] != sha256(inventory_raw).hexdigest()
            or built["base_head"] != inventory["base_head"] or built["tested_source_commit"] is not None):
        raise ValueError("actual successful current-overlay build receipt required")
    binary = Path(built["binary_path"])
    info = binary.stat()
    if (not binary.is_absolute() or binary.is_symlink() or not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1 or not 0 < info.st_size <= 256 * 1024 * 1024
            or sha256(binary.read_bytes()).hexdigest() != built["binary_sha256"]):
        raise ValueError("actual pinned native binary differs")
    output = args.output.absolute()
    output.mkdir(mode=0o700)
    (output / "inventory.original.json").write_bytes(inventory_raw)
    (output / "build-receipt.original.json").write_bytes(build_raw)
    (output / "V3_RUN_RESULT.original.json").write_bytes(prior_raw)
    write(output / "RUN_REQUEST.json", {
        "schema": "hepta-direct-pair-cleanup-controls-v4", "tests": [*C_NAMES, D08], "retries": 0,
        "base_head": inventory["base_head"], "tested_source_commit": None, "before": before,
        "binary_sha256": built["binary_sha256"],
        "historical_v3": {"sha256": V3_RESULT_SHA256, "passed": 15, "errors": 1, "skipped": 0},
        "pure_cases": list(C_NAMES[:6]), "pure_signal_wait_and_rusage_are_synthetic": True,
        "actual_cleanup_helpers": 1, "actual_helper_collectors": 1,
        "expected_isolated_contexts": 1, "expected_arm_starts": {"Parent": 1, "Candidate": 0},
        "expected_observer_attempts": 0, "expected_owner_children": 1,
        "expected_setup_commands": 1, "expected_make_request_commands": 1,
        "original_fifteen_cases_reexecuted": False, "original_crate_gate_reexecuted": False,
        "production_reward_authorized": False,
    })
    os.environ["HEPTA_DIRECT_PAIR_CONTROL_OUTPUT"] = str(output)
    os.environ["HEPTA_DIRECT_PAIR_BRIDGE_BINARY"] = str(binary)
    from control_cleanup_v4 import CleanupControls
    from control_acceptance_v1 import AcceptanceControls, read_ready_child_start
    from direct_pair_process import read_ready_wait4

    if tuple(unittest.defaultTestLoader.getTestCaseNames(CleanupControls)) != C_NAMES:
        raise ValueError("fixed seven-case cleanup roster differs")
    suite = unittest.TestSuite([*(CleanupControls(name) for name in C_NAMES), AcceptanceControls(D08)])
    result = None
    try:
        result = unittest.TextTestRunner(
            verbosity=2, stream=sys.stderr, warnings="always",
            resultclass=lambda *a, **kw: RetainedResult(*a, evidence=output, **kw)).run(suite)
    finally:
        readback_errors = []

        def retained_read(label, action):
            try:
                return action()
            except Exception as error:
                readback_errors.append({"label": label, "type": type(error).__name__,
                                        "message": str(error)[:2048]})
                return None

        after = retained_read("source-after", lambda: source_readback(inventory))
        contexts = sorted(output.glob("test_D*/*/context.json"))
        starts = {"Parent": 0, "Candidate": 0}
        observers = 0
        for kind_path in output.glob("test_D*/*/host-archive/command-*/kind.txt"):
            kind = kind_path.read_text()
            marker = kind_path.parent / "owned/child-started.json"
            if kind.startswith("arm-") and retained_read(str(marker), lambda: read_ready_child_start(marker)) is not None:
                starts[kind.removeprefix("arm-")] += 1
            observers += kind == "bridge-observe"
        children = []
        for path in output.glob("test_D*/*/*/command.request.json"):
            value = retained_read(str(path), lambda: json.loads(path.read_bytes()))
            if isinstance(value, dict) and "mode" in value:
                children.append(path)
        setup = list(output.glob("test_D*/*/setup/command.request.json"))
        make = list(output.glob("test_D*/*/make-*/command.request.json"))
        helper = output / C_NAMES[6] / "actual-owned-helper"
        helper_started = retained_read("helper-child-start", lambda: read_ready_child_start(helper / "child-started.json"))
        helper_wait4 = retained_read("helper-wait4", lambda: read_ready_wait4(helper)) if helper.is_dir() else None
        historical_unchanged = retained_read("original-v3", lambda: args.v3_result.read_bytes() == prior_raw)
        actual = {"isolated_contexts": len(contexts), "arm_starts": starts,
                  "observer_attempts": observers, "owner_children": len(children),
                  "setup_commands": len(setup), "make_request_commands": len(make),
                  "actual_cleanup_helpers": int(helper_started is not None),
                  "actual_helper_collectors": int(helper_started is not None),
                  "helper_wait4_original_confirmed": helper_wait4 is not None}
        expected = {"isolated_contexts": 1, "arm_starts": {"Parent": 1, "Candidate": 0},
                    "observer_attempts": 0, "owner_children": 1, "setup_commands": 1,
                    "make_request_commands": 1, "actual_cleanup_helpers": 1,
                    "actual_helper_collectors": 1, "helper_wait4_original_confirmed": True}
        success = (result is not None and result.wasSuccessful() and result.testsRun == 8
                   and not result.skipped and actual == expected and not readback_errors
                   and historical_unchanged is True)
        write(output / "RUN_RESULT.json", {
            "schema": "hepta-direct-pair-cleanup-controls-v4", "success": success,
            "tests_run": 0 if result is None else result.testsRun,
            "failures": [] if result is None else [(test.id(), error) for test, error in result.failures],
            "errors": [] if result is None else [(test.id(), error) for test, error in result.errors],
            "skipped": [] if result is None else [(test.id(), why) for test, why in result.skipped],
            "actual": actual, "expected": expected, "after": after, "source_unchanged": before == after,
            "historical_v3_sha256": V3_RESULT_SHA256, "historical_v3_success": False,
            "historical_v3_result_unchanged": historical_unchanged,
            "readback_errors": readback_errors, "counts_complete": not readback_errors,
            "original_fifteen_cases_reexecuted": False, "original_crate_gate_reexecuted": False,
            "tested_source_commit": None, "production_reward_authorized": False,
            "full_lifecycle_net_utility_established": False,
        })
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
