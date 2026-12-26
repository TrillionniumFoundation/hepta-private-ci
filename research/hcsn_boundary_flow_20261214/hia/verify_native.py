"""Compare actual HIA native outputs to the separately frozen integer oracle."""

import hashlib
import gzip
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent


def main():
    measured = json.loads((HERE / "native_measurements.json").read_text())
    full_measurement_bytes = gzip.decompress((HERE / "measurements.retained.json.gz").read_bytes())
    full_measurement_sha = hashlib.sha256(full_measurement_bytes).hexdigest()
    if full_measurement_sha != measured["measurement_artifact"]["sha256"]:
        raise ValueError("retained measurement full identity mismatch")
    full_measurement = json.loads(full_measurement_bytes)
    if full_measurement["native_runs"] != measured["native_runs"]:
        raise ValueError("extracted native values differ from retained measurement")
    workload_bytes = (HERE / "workload.json").read_bytes()
    workload = json.loads(workload_bytes)
    reference = json.loads((HERE / "python_reference.json").read_text())
    if hashlib.sha256(workload_bytes).hexdigest() != measured["workload_artifact"]["sha256"]:
        raise ValueError("native workload identity mismatch")
    expected = workload["cases"]
    results = {}
    for side in ("baseline", "candidate"):
        report = measured["native_runs"][side]["normal"]["report"]
        if report["artifact_sha256"] != measured["native_artifact"]["sha256"]:
            raise ValueError("native machine identity mismatch")
        observations = report["observations"]
        if not (report["complete"] and report["planned_cases"] == len(expected)
                and report["completed_cases"] == len(expected) == len(observations)):
            raise ValueError("incomplete native point set")
        mismatches = []
        for index, (actual, case) in enumerate(zip(observations, expected, strict=True)):
            if (actual["status"] != case["expected"]["status"]
                    or actual["values"] != case["expected"]["values"]
                    or actual["mismatch"]):
                mismatches.append({"index": index, "actual": actual, "expected": case})
        errors = []
        for index, row in enumerate(reference["rows"]):
            if expected[index]["arguments"] != [row["x_q24"]]:
                raise ValueError("reference/native point ordering mismatch")
            native_value = observations[index]["values"][0] / reference["scale"]
            errors.append(abs(native_value - row["exact_python_force"]))
        results[side] = {"actual_native_cases": len(observations),
                         "bit_exact_mismatch_count": len(mismatches),
                         "mismatches": mismatches,
                         "max_native_vs_real_python_error": max(errors),
                         "real_point_count": len(errors),
                         "measured_calls": report["measured_calls"],
                         "warmup_iterations": report["warmup"],
                         "repetitions": report["repetitions"],
                         "total_native_ns": int(report["total_native_ns"]),
                         "mean_ns_per_measured_call": int(report["total_native_ns"]) / report["measured_calls"],
                         "timing_scope": report["timing_scope"]}
    passed = all(x["bit_exact_mismatch_count"] == 0 and
                 x["max_native_vs_real_python_error"] <= reference["sample_value_gate"]
                 for x in results.values())
    result = {"schema": "hcsn.restoring.q24.native-qualification.v1", "pass": passed,
              "workload_artifact": measured["workload_artifact"],
              "native_artifact": measured["native_artifact"],
              "measurement_artifact": measured["measurement_artifact"],
              "full_measurement_verified": True,
              "full_measurement_sha256": full_measurement_sha,
              "full_measurement_bytes": len(full_measurement_bytes),
              "native_runs_match_full_artifact": True,
              "native_measurements_file_sha256": hashlib.sha256((HERE / "native_measurements.json").read_bytes()).hexdigest(),
              "python_reference_file_sha256": hashlib.sha256((HERE / "python_reference.json").read_bytes()).hexdigest(),
              "runs": results,
              "oracle_scope": "Actual native returns independently compared with each frozen workload expected integer, then decoded and compared with the real-valued Python restoring field. Same-artifact baseline/candidate parity is not the correctness oracle.",
              "relative_speedup_claim": False, "all_real_error_proved": False,
              "training_or_AD_implemented": False, "global_adoption": False}
    (HERE / "native_qualification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
