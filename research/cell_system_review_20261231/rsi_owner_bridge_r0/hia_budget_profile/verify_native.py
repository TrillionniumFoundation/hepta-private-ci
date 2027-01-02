"""Check retained observations only; never load an ELF or run a workload."""

import argparse
import hashlib
import json
from pathlib import Path

from reference import inverse_alpha


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workload", type=Path, required=True)
    parser.add_argument("--native-runs", type=Path, required=True)
    parser.add_argument("--native-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    workload_raw = args.workload.read_bytes()
    native_raw = args.native_runs.read_bytes()
    workload = json.loads(workload_raw)
    native = json.loads(native_raw)
    cases = workload["cases"]
    assert workload["warmup_iterations"] == 0 and workload["repetitions"] == 1
    assert set(native) == {"baseline", "candidate"}
    summaries = {}
    for side in ("baseline", "candidate"):
        run = native[side]
        record = run["normal"]
        report = record["report"]
        assert not run["traps"]
        assert record["started"] and record["termination_confirmed"]
        assert record["status"] == "returned" and record["returncode"] == 0
        assert report["complete"] and report["artifact_sha256"] == args.native_sha256
        assert report["planned_cases"] == report["completed_cases"] == len(cases)
        assert report["measured_calls"] == len(cases)
        assert report["warmup"] == 0 and report["repetitions"] == 1
        assert len(report["observations"]) == len(cases)
        summaries[side] = {key: record[key] for key in
                           ("returncode", "started", "status", "termination_confirmed", "wall_ns",
                            "stdout_sha256", "stderr_sha256")}
        summaries[side].update({key: report[key] for key in
                               ("artifact_sha256", "complete", "completed_cases", "measured_calls",
                                "planned_cases", "repetitions", "warmup", "total_native_ns", "timing_scope")})
    rows = []
    for index, case in enumerate(cases):
        expected = case["expected"]
        assert case["function"] == "rsi_budget_inverse_alpha"
        assert expected == {"status": "returned", "values": [inverse_alpha(*case["arguments"])]}
        row = {"case_index": index, "arguments": case["arguments"], "expected": expected}
        for side in ("baseline", "candidate"):
            observed = native[side]["normal"]["report"]["observations"][index]
            assert observed["mismatch"] is False
            assert {key: observed[key] for key in ("status", "values")} == expected
            row[side] = observed
        rows.append(row)
    output = {"schema": "hepta.rsi-budget-profile.native-cases.v1", "status": "passed",
              "workload_sha256": hashlib.sha256(workload_raw).hexdigest(),
              "retained_native_runs_sha256": hashlib.sha256(native_raw).hexdigest(),
              "native_sha256": args.native_sha256, "distinct_cases": len(cases),
              "actual_native_calls": 2 * len(cases), "mismatches": 0, "traps": 0,
              "same_elf_both_sides": True, "independent_implementations": False,
              "side_summaries": summaries, "cases": rows}
    raw = (json.dumps(output, indent=2, sort_keys=True) + "\n").encode()
    args.output.write_bytes(raw)
    print(json.dumps({"status": "passed", "cases": len(cases), "actual_native_calls": 2 * len(cases),
                      "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}))


if __name__ == "__main__":
    main()
