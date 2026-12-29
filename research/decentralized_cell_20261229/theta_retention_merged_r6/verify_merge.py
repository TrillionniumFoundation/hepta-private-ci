"""Fresh local qualification and source/count-gate fault injection for R6."""
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent


def main():
    out = HERE / "evidence"
    out.mkdir(exist_ok=False)
    upstream = HERE / "upstream/tools/hcsn/theta_memory_20261229"
    (upstream / "qualify.py").write_bytes((HERE / "upstream-qualify.py").read_bytes())
    candidate = HERE / "candidate/tools/hcsn/theta_memory_20261229"
    environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    calls = []
    for label, source in (("upstream489_42", upstream), ("merged_r6_48", candidate)):
        destination = out / (label + ".json")
        command = [sys.executable, str(source / "qualify.py"), "--output", str(destination)]
        start = time.perf_counter()
        completed = subprocess.run(command, capture_output=True, text=True, env=environment)
        elapsed = time.perf_counter() - start
        (out / (label + ".stdout")).write_text(completed.stdout)
        (out / (label + ".stderr")).write_text(completed.stderr)
        calls.append(dict(label=label, command=command, returncode=completed.returncode,
                          elapsed_seconds=elapsed, result=destination.name))
    test_code = (
        "import json,sys,unittest; "
        "suite=unittest.defaultTestLoader.loadTestsFromName('test_retention_witness'); "
        "result=unittest.TextTestRunner(verbosity=2).run(suite); "
        "print(json.dumps(dict(tests_run=result.testsRun,failures=len(result.failures),"
        "errors=len(result.errors),successful=result.wasSuccessful()))); "
        "sys.exit(0 if result.wasSuccessful() and result.testsRun==6 else 1)"
    )
    start = time.perf_counter()
    completed = subprocess.run([sys.executable, "-c", test_code], cwd=candidate,
                               capture_output=True, text=True, env=environment)
    (out / "witness_tests.stdout").write_text(completed.stdout)
    (out / "witness_tests.stderr").write_text(completed.stderr)
    calls.append(dict(label="six_witness_unit_tests", returncode=completed.returncode,
                      elapsed_seconds=time.perf_counter() - start,
                      result=json.loads(completed.stdout)))
    (out / "EXECUTION_RECEIPTS.json").write_text(json.dumps(calls, indent=2) + "\n")
    assert all(call["returncode"] == 0 for call in calls), calls
    previous = json.loads((out / "upstream489_42.json").read_text())
    actual = json.loads((out / "merged_r6_48.json").read_text())
    assert previous["qualification_revision"] == 5
    assert previous["checked"] == previous["passed"] == 42
    assert actual["qualification_revision"] == 6
    assert actual["checked"] == actual["passed"] == 48
    previous_rows = {row["name"]: row for row in previous["checks"]}
    actual_rows = {row["name"]: row for row in actual["checks"]}
    assert len(actual_rows) == 48
    assert all(actual_rows[name] == row for name, row in previous_rows.items())
    assert len(set(actual_rows) - set(previous_rows)) == 6
    source_hashes = {name: hashlib.sha256((candidate / name).read_bytes()).hexdigest()
                     for name in ("qualify.py", "memory.py")}
    assert source_hashes == actual["source_sha256"]
    runner_path = HERE / "candidate/tools/hcsn/qualification_20261229/run_cpu.py"
    spec = importlib.util.spec_from_file_location("merged_cpu_runner", runner_path)
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    gate = runner.theta_memory_qualification_passes
    cases = [("actual_revision6_exact48_source_bound", actual, True),
             ("upstream_revision5_exact42", previous, False),
             ("missing_result", None, False)]
    old_path = HERE.parent / "theta-retention-portability/cloud/collected"
    old_results = list(old_path.glob("**/candidate.json"))
    # Do not assume the cloud artifact's filenames: source-bound identity above
    # is checked independently, and explicit revision/count mutations follow.
    for key, value, label in (
        ("qualification_revision", 5, "stale_revision5"),
        ("checked", 47, "missing_control_count47"),
        ("checked", 49, "extra_control_count49"),
        ("passed", 47, "one_unpassed_control"),
        ("schema", "foreign.qualification", "foreign_schema"),
    ):
        payload = copy.deepcopy(actual)
        payload[key] = value
        cases.append((label, payload, False))
    for name in ("qualify.py", "memory.py"):
        payload = copy.deepcopy(actual)
        payload["source_sha256"][name] = "0" * 64
        cases.append(("stale_source_" + name, payload, False))
    payload = copy.deepcopy(actual)
    payload["checks"].pop()
    cases.append(("counter_claim48_but47_rows", payload, False))
    payload = copy.deepcopy(actual)
    payload["checks"][0]["passed"] = False
    cases.append(("counter_claim48_but_failed_row", payload, False))
    payload = copy.deepcopy(actual)
    payload["checks"][1]["name"] = payload["checks"][0]["name"]
    cases.append(("duplicate_control_name", payload, False))
    for missing in ("materialized_retention_dyadic_p43",
                    "portable_materialized_retention_violation_pow2_40",
                    "portable_materialized_retention_positive_pow2_40"):
        payload = copy.deepcopy(actual)
        next(row for row in payload["checks"] if row["name"] == missing)["name"] = "unrelated_replacement"
        cases.append(("missing_required_" + missing, payload, False))
    results = []
    for label, payload, expected in cases:
        observed = gate(payload, source_hashes)
        results.append(dict(case=label, expected=expected, observed=observed,
                            passed=observed is expected))
    summary = dict(
        schema="ce99.theta-retention-merged-r6.local-qualification.v1",
        new_source_qualification=True, full_hcsn_ci_rerun=False,
        old_cloud_45_check_receipts_reused=False,
        environment=actual["environment"],
        upstream_checked=previous["checked"], upstream_passed=previous["passed"],
        merged_checked=actual["checked"], merged_passed=actual["passed"],
        all_upstream42_results_retained_exactly=True,
        common39_unchanged=True, added_controls=sorted(set(actual_rows) - set(previous_rows)),
        six_witness_unit_tests=calls[-1]["result"],
        gate_cases=results, gate_passed=sum(row["passed"] for row in results),
        gate_checked=len(results), source_sha256=source_hashes,
        runner_sha256=hashlib.sha256(runner_path.read_bytes()).hexdigest(),
    )
    (out / "SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n")
    assert all(row["passed"] for row in results), results
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
