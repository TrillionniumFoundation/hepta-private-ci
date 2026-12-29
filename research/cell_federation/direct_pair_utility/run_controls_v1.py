"""Run only the sixteen frozen Unix direct-pair controls, once, with originals."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import time
import unittest

ROOT = Path(__file__).resolve().parents[3]
NAMES = (
    "test_D01_unknown_propensity_is_not_ope",
    "test_D02_two_real_arms_one_whole_batch",
    "test_D03_exact_input_environment_artifact_call",
    "test_D04_actual_role_and_signature_checks",
    "test_D05_confirmed_failure_uses_frozen_zero_rule",
    "test_D06_timeout_and_missing_are_distinct",
    "test_D07_full_task_manifest_is_required",
    "test_D08_missing_wait4_is_not_complete_cost",
    "test_D09_source_call_cost_claims_survive_terminals",
    "test_D10_exact_retry_reads_original_and_separate_costs",
    "test_D11_two_process_claim_race_and_old_writer_ordering",
    "test_D12_claim_commit_crash_orphan_risk_and_joint_bounds",
    "test_D13_crash_between_arms_keeps_partial_original",
    "test_D14_crash_after_original_recovers_without_actions",
    "test_D15_complete_original_sync_ack_uncertainty",
    "test_D16_real_revoke_and_historical_crossing_boundary",
)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def write(path, value):
    raw = canonical(value)
    with Path(path).open("xb") as target:
        target.write(raw)
        target.flush()
        os.fsync(target.fileno())
    return raw


def source_readback(inventory):
    if inventory["repo"] != str(ROOT) or inventory["schema"] != "hepta-direct-pair-source-freeze-v1":
        raise ValueError("exact source inventory and workspace required")
    actual_head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if actual_head != inventory["base_head"]:
        raise ValueError("frozen base HEAD changed; no automatic source rebinding")
    declared = {row["path"] for row in inventory["source_files"]}
    for root in inventory["source_roots"]:
        for path in (ROOT / root).rglob("*"):
            relative = path.relative_to(ROOT)
            if any(part in ("target", "__pycache__", ".git", ".venv")
                   or part.startswith(".hepta-lock-") for part in relative.parts):
                continue
            if (path.is_symlink() or path.is_file()) and relative.as_posix() not in declared:
                raise ValueError("new unbound source file: " + relative.as_posix())
    actual = []
    for row in inventory["source_files"]:
        path = ROOT / row["path"]
        if path.is_symlink():
            value = {"path": row["path"], "kind": "symlink", "target": os.readlink(path)}
        else:
            before = path.stat()
            if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
                raise ValueError("original regular single-link source required")
            raw = path.read_bytes()
            after = path.stat()
            identity = lambda item: (item.st_dev, item.st_ino, item.st_size, item.st_mtime_ns, item.st_ctime_ns)
            if identity(before) != identity(after):
                raise ValueError("source changed during readback")
            value = {"path": row["path"], "kind": "file", "bytes": len(raw), "sha256": sha256(raw).hexdigest()}
        expected = {key: row[key] for key in value}
        if value != expected:
            raise ValueError("frozen source differs: " + row["path"])
        actual.append(value)
    return {"base_head": actual_head, "checked_files": len(actual),
            "source_rows_sha256": sha256(canonical(actual)).hexdigest()}


class RetainedResult(unittest.TextTestResult):
    def __init__(self, *args, evidence, **kwargs):
        super().__init__(*args, **kwargs)
        self.evidence, self.case_rows, self.active = evidence, [], {}

    def startTest(self, test):
        super().startTest(test)
        self.active[test.id()] = (time.monotonic_ns(), time.process_time_ns())
        write(self.evidence / ("start-" + test._testMethodName + ".json"),
              {"test": test.id(), "started_unix_ns": time.time_ns(), "pid": os.getpid()})

    def stopTest(self, test):
        wall, cpu = self.active.pop(test.id())
        row = {"test": test.id(), "wall_ns": time.monotonic_ns() - wall,
               "runner_process_cpu_ns": time.process_time_ns() - cpu,
               "scope": "control-runner-overhead-not-paired-utility-cost"}
        self.case_rows.append(row)
        write(self.evidence / ("finish-" + test._testMethodName + ".json"), row)
        super().stopTest(test)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--build-receipt", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if os.name != "posix":
        raise ValueError("the owned wait4/process-group composition is explicitly Unix-only")
    inventory_raw = args.inventory.read_bytes()
    inventory = json.loads(inventory_raw)
    before = source_readback(inventory)
    built = json.loads(args.build_receipt.read_bytes())
    if (built["schema"] != "hepta-direct-pair-native-build-v1" or built["exit_code"] != 0
            or built["source_inventory_sha256"] != sha256(inventory_raw).hexdigest()
            or built["base_head"] != inventory["base_head"] or built["tested_source_commit"] is not None):
        raise ValueError("actual successful same-overlay build receipt required")
    binary = Path(built["binary_path"])
    info = binary.stat()
    if (not binary.is_absolute() or binary.is_symlink() or not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1 or not 0 < info.st_size <= 256 * 1024 * 1024
            or sha256(binary.read_bytes()).hexdigest() != built["binary_sha256"]):
        raise ValueError("actual pinned built binary differs")
    output = args.output.absolute()
    output.mkdir(mode=0o700)
    (output / "inventory.original.json").write_bytes(inventory_raw)
    (output / "build-receipt.original.json").write_bytes(args.build_receipt.read_bytes())
    write(output / "RUN_REQUEST.json", {
        "schema": "hepta-direct-pair-finite-controls-v1", "tests": list(NAMES), "retries": 0,
        "base_head": inventory["base_head"], "tested_source_commit": None, "before": before,
        "binary_sha256": built["binary_sha256"], "host": os.uname().sysname,
        "machine": os.uname().machine, "python": sys.version,
        "expected_isolated_contexts": 33, "expected_arm_starts": {"Parent": 25, "Candidate": 23},
        "expected_observer_attempts": 23, "expected_owner_children": 8,
        "pure_validation": {
            "python_deadline_boundary_subcases": 3,
            "python_wait4_marker_checks": 6, "python_child_start_checks": 4,
            "native_boundary_test": "execution::tests::observed_deadline_boundary_is_inclusive_and_consistent",
            "native_test_runs_in": "registered-scoped-all-targets-crate-gate",
            "additional_arm_starts": 0,
        },
        "all_original_failures_retained": True, "production_reward_authorized": False,
    })
    os.environ["HEPTA_DIRECT_PAIR_CONTROL_OUTPUT"] = str(output)
    os.environ["HEPTA_DIRECT_PAIR_BRIDGE_BINARY"] = str(binary)
    # Only frozen control modules are imported after complete source readback.
    from control_acceptance_v1 import AcceptanceControls
    from control_durability_v1 import DurabilityControls

    discovered = tuple(sorted(unittest.defaultTestLoader.getTestCaseNames(AcceptanceControls)
                              + unittest.defaultTestLoader.getTestCaseNames(DurabilityControls)))
    if discovered != NAMES:
        raise ValueError("frozen sixteen-control roster differs")
    suite = unittest.TestSuite(
        (AcceptanceControls if index < 8 else DurabilityControls)(name)
        for index, name in enumerate(NAMES))
    test_result = None
    try:
        test_result = unittest.TextTestRunner(
            verbosity=2, stream=sys.stderr, warnings="always",
            resultclass=lambda *a, **kw: RetainedResult(*a, evidence=output, **kw)).run(suite)
    finally:
        # This is readback, not a second control execution.
        after = source_readback(inventory)
        contexts = sorted(output.glob("test_D*/*/context.json"))
        arm_starts = {"Parent": 0, "Candidate": 0}
        observers = 0
        for kind_path in output.glob("test_D*/*/host-archive/command-*/kind.txt"):
            kind = kind_path.read_text()
            if kind.startswith("arm-") and (kind_path.parent / "owned/child-started.json").exists():
                arm_starts[kind.removeprefix("arm-")] += 1
            observers += kind == "bridge-observe"
        children = sorted(output.glob("test_D*/*/*/command.request.json"))
        children = [path for path in children if "mode" in json.loads(path.read_bytes())]
        counts = {"isolated_contexts": len(contexts), "arm_starts": arm_starts,
                  "observer_attempts": observers, "owner_children": len(children)}
        expected = {"isolated_contexts": 33, "arm_starts": {"Parent": 25, "Candidate": 23},
                    "observer_attempts": 23, "owner_children": 8}
        success = (test_result is not None and test_result.wasSuccessful()
                   and test_result.testsRun == 16 and not test_result.skipped and counts == expected)
        write(output / "RUN_RESULT.json", {
            "success": success, "tests_run": 0 if test_result is None else test_result.testsRun,
            "failures": [] if test_result is None else [(test.id(), error) for test, error in test_result.failures],
            "errors": [] if test_result is None else [(test.id(), error) for test, error in test_result.errors],
            "skipped": [] if test_result is None else [(test.id(), why) for test, why in test_result.skipped],
            "actual": counts, "expected": expected, "after": after,
            "source_unchanged": before == after, "tested_source_commit": None,
            "production_reward_authorized": False, "full_lifecycle_net_utility_established": False,
        })
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
