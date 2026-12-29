"""Run only the fixed D08 recovery-cost assertion successor; preserve all prior outcomes."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import sys
import unittest

from run_controls_v1 import RetainedResult, source_readback, write

D08 = "test_D08_missing_wait4_is_not_complete_cost"
V3_SHA256 = "07fcc52801b9cd8ce908fbb56d5d0d00de6185fcf2c363c92df092007d003198"
V5_SHA256 = "d98c517b25dd1b8dbbad068733789ecdbeb7b657312c0d15605d4b3501de2ed0"
EXPECTED_KINDS = ["bridge-admit", "bridge-current", "bridge-inputs", "arm-Parent",
                  "completion-cost", "bridge-verify", "completion-cost"]


def main():
    parser = argparse.ArgumentParser()
    for name in ("inventory", "build-receipt", "v3-result", "v5-result", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    if os.name != "posix":
        raise ValueError("actual owned process composition is Unix-only")
    inventory_raw = args.inventory.read_bytes()
    inventory = json.loads(inventory_raw)
    before = source_readback(inventory)
    v3_raw, v5_raw = args.v3_result.read_bytes(), args.v5_result.read_bytes()
    if sha256(v3_raw).hexdigest() != V3_SHA256 or sha256(v5_raw).hexdigest() != V5_SHA256:
        raise ValueError("exact original V3 error and V5 failure must remain unchanged")
    v3, v5 = json.loads(v3_raw), json.loads(v5_raw)
    if (v3["tests_run"] != 16 or v3["success"] or len(v3["errors"]) != 1
            or v5["tests_run"] != 8 or v5["success"] or len(v5["failures"]) != 1
            or v5["errors"] or v5["skipped"]):
        raise ValueError("this one-case successor cannot replace either original outcome")
    build_raw = args.build_receipt.read_bytes()
    built = json.loads(build_raw)
    if (built["schema"] != "hepta-direct-pair-native-build-v1" or built["exit_code"] != 0
            or built["source_inventory_sha256"] != sha256(inventory_raw).hexdigest()
            or built["base_head"] != inventory["base_head"] or built["tested_source_commit"] is not None
            or built["binary_equal_to_actual_v3"] is not True):
        raise ValueError("actual successful current-overlay build with unchanged native binary required")
    binary = Path(built["binary_path"])
    info = binary.stat()
    if (not binary.is_absolute() or binary.is_symlink() or not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1 or not 0 < info.st_size <= 256 * 1024 * 1024
            or sha256(binary.read_bytes()).hexdigest() != built["binary_sha256"]):
        raise ValueError("actual pinned native binary differs")
    output = args.output.absolute()
    output.mkdir(mode=0o700)
    for name, raw in (("inventory.original.json", inventory_raw),
                      ("build-receipt.original.json", build_raw),
                      ("V3_RUN_RESULT.original.json", v3_raw), ("V5_RUN_RESULT.original.json", v5_raw)):
        (output / name).write_bytes(raw)
    write(output / "RUN_REQUEST.json", {
        "schema": "hepta-direct-pair-recovery-cost-control-v6", "tests": [D08], "retries": 0,
        "base_head": inventory["base_head"], "tested_source_commit": None, "before": before,
        "binary_sha256": built["binary_sha256"], "expected_command_kinds": EXPECTED_KINDS,
        "historical_v3": {"sha256": V3_SHA256, "passed": 15, "errors": 1},
        "historical_v5": {"sha256": V5_SHA256, "passed": 7, "failures": 1},
        "C01_through_C07_reexecuted": False, "other_fifteen_controls_reexecuted": False,
        "original_crate_gate_reexecuted": False, "production_reward_authorized": False,
    })
    os.environ["HEPTA_DIRECT_PAIR_CONTROL_OUTPUT"] = str(output)
    os.environ["HEPTA_DIRECT_PAIR_BRIDGE_BINARY"] = str(binary)
    from control_acceptance_v1 import AcceptanceControls, read_ready_child_start

    result = None
    try:
        result = unittest.TextTestRunner(
            verbosity=2, stream=sys.stderr, warnings="always",
            resultclass=lambda *a, **kw: RetainedResult(*a, evidence=output, **kw)).run(
                unittest.TestSuite([AcceptanceControls(D08)]))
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
        case = output / D08 / "case"
        kinds, starts, owned_commands = [], {"Parent": 0, "Candidate": 0}, 0
        for path in sorted(case.glob("host-archive/command-*/kind.txt")):
            kind = retained_read(str(path), path.read_text)
            kinds.append(kind)
            marker = path.parent / "owned/child-started.json"
            ready = retained_read(str(marker), lambda: read_ready_child_start(marker))
            if ready is not None:
                owned_commands += 1
                if kind in ("arm-Parent", "arm-Candidate"):
                    starts[kind.removeprefix("arm-")] += 1
        children = []
        for path in case.glob("*/command.request.json"):
            value = retained_read(str(path), lambda: json.loads(path.read_bytes()))
            if isinstance(value, dict) and "mode" in value:
                children.append(path)
        historical_unchanged = retained_read("original-results", lambda: (
            args.v3_result.read_bytes() == v3_raw and args.v5_result.read_bytes() == v5_raw))
        actual = {
            "isolated_contexts": len(list(output.glob("test_D*/*/context.json"))),
            "command_kinds": kinds, "arm_starts": starts, "owned_command_starts": owned_commands,
            "observer_attempts": kinds.count("bridge-observe"), "owner_children": len(children),
            "setup_commands": len(list(case.glob("setup/command.request.json"))),
            "make_request_commands": len(list(case.glob("make-*/command.request.json"))),
            "completion_cost_records": kinds.count("completion-cost"),
        }
        expected = {"isolated_contexts": 1, "command_kinds": EXPECTED_KINDS,
            "arm_starts": {"Parent": 1, "Candidate": 0}, "owned_command_starts": 5,
            "observer_attempts": 0, "owner_children": 1, "setup_commands": 1,
            "make_request_commands": 1, "completion_cost_records": 2}
        success = (result is not None and result.wasSuccessful() and result.testsRun == 1
            and not result.skipped and actual == expected and not readback_errors
            and before == after and historical_unchanged is True)
        write(output / "RUN_RESULT.json", {
            "schema": "hepta-direct-pair-recovery-cost-control-v6", "success": success,
            "tests_run": 0 if result is None else result.testsRun,
            "failures": [] if result is None else [(test.id(), error) for test, error in result.failures],
            "errors": [] if result is None else [(test.id(), error) for test, error in result.errors],
            "skipped": [] if result is None else [(test.id(), why) for test, why in result.skipped],
            "actual": actual, "expected": expected, "after": after, "source_unchanged": before == after,
            "historical_v3_sha256": V3_SHA256, "historical_v5_sha256": V5_SHA256,
            "historical_original_results_unchanged": historical_unchanged,
            "readback_errors": readback_errors, "counts_complete": not readback_errors,
            "C01_through_C07_reexecuted": False, "other_fifteen_controls_reexecuted": False,
            "original_crate_gate_reexecuted": False, "tested_source_commit": None,
            "production_reward_authorized": False, "full_lifecycle_net_utility_established": False,
        })
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
