#!/usr/bin/env python3
"""Check the merged orchestration gate against the actual 48-control result."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import time

SCRIPT = Path(__file__).resolve()
ROOT = next(parent for parent in SCRIPT.parents
            if (parent / "tools/hcsn/qualification_20261229/run_cpu.py").is_file())
EVIDENCE = (SCRIPT.parent if (SCRIPT.parent / "theta_memory_actual.json").is_file()
            else SCRIPT.parent / "evidence")


def main():
    started = time.perf_counter()
    runner = ROOT / "tools/hcsn/qualification_20261229/run_cpu.py"
    spec = importlib.util.spec_from_file_location("merged_cpu_gate", runner)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result_path = EVIDENCE / "theta_memory_actual.json"
    result = json.loads(result_path.read_text())
    source_dir = ROOT / "tools/hcsn/theta_memory_20261229"
    expected = {
        name: hashlib.sha256((source_dir / name).read_bytes()).hexdigest()
        for name in ("qualify.py", "memory.py")
    }
    cases = [("actual_revision_6_result", result, expected, True)]
    stale = copy.deepcopy(result)
    stale["qualification_revision"] = 5
    cases.append(("older_revision_rejected", stale, expected, False))
    old_count = copy.deepcopy(result)
    old_count["checked"] = old_count["passed"] = 42
    cases.append(("older_control_count_rejected", old_count, expected, False))
    wrong_source = dict(expected)
    wrong_source["memory.py"] = "0" * 64
    cases.append(("changed_source_identity_rejected", result, wrong_source, False))
    duplicate = copy.deepcopy(result)
    duplicate["checks"][-1] = copy.deepcopy(duplicate["checks"][0])
    cases.append(("duplicate_check_name_rejected", duplicate, expected, False))
    missing_retention = copy.deepcopy(result)
    row = next(row for row in missing_retention["checks"]
               if row["name"] == "materialized_retention_dyadic_p43")
    row["name"] = "unrelated_passed_check"
    cases.append(("required_retention_control_rejected", missing_retention, expected, False))
    observations = []
    for name, payload, sources, accepted in cases:
        actual = module.theta_memory_qualification_passes(payload, sources)
        observations.append({"name": name, "expected_acceptance": accepted,
                             "actual_acceptance": actual, "passed": actual == accepted})
    report = {
        "schema": "hepta.main-reconciliation.theta-memory-gate.v1",
        "fixed_source_commit": "b05b25b1fd5481637bcc5d2122c0f88c82228bd7",
        "python": platform.python_version(),
        "source_sha256": {
            "run_cpu.py": hashlib.sha256(runner.read_bytes()).hexdigest(),
            **expected,
            "verify_merged_gate.py": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        },
        "actual_result_sha256": hashlib.sha256(result_path.read_bytes()).hexdigest(),
        "actual_qualification_controls": {"checked": result["checked"], "passed": result["passed"]},
        "gate_checks": observations,
        "all_gate_checks_passed": all(row["passed"] for row in observations),
        "full_cpu_qualification_executed": False,
        "model_quality_gate_passed": result["frozen_readout_edit"]["heldout_quality_gate_passed"],
        "candidate_admitted": result["frozen_readout_edit"]["candidate_admitted"],
        "elapsed_seconds": time.perf_counter() - started,
        "scope": "Actual numerical result and orchestration merge validation. The synthetic readout fit is not a foundation-model or held-out quality improvement.",
    }
    path = EVIDENCE / "MERGED_GATE_RESULTS.json"
    path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report, indent=2, allow_nan=False))
    if not report["all_gate_checks_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
