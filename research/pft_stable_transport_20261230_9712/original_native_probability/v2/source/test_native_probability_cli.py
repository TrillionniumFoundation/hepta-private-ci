"""Two real operator/CLI process controls; reuse the unchanged 31 API/math controls."""
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time

SOURCE = Path(__file__).parent
sys.path.insert(0, str(SOURCE))
import test_native_probability as fixture_api


def record(path):
    raw = path.read_bytes()
    return {"name": path.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    q = json.load(sys.stdin)
    out = Path(q["out_dir"])
    started = time.perf_counter()
    before = resource.getrusage(resource.RUSAGE_SELF)
    rows = []
    for variant in ["success", "input_digest"]:
        row = {"name": "operator_binary_stdin_" + variant, "passed": False}
        try:
            with tempfile.TemporaryDirectory(dir=out, prefix="cli-fixture-") as temporary:
                root = Path(temporary)
                request = fixture_api.fixture(root, variant, SOURCE)
                output = Path(request["out_dir"])
                output.rmdir()
                entry = SOURCE / "native_probability_audit.py"
                operator_request = {"mode": "audit", "request_id": "synthetic-cli-v2-" + variant,
                    "entry": str(entry), "entry_sha256": record(entry)["sha256"],
                    "out_dir": str(output), "child_request": request}
                completed = subprocess.run([sys.executable, "-I", "-B", str(SOURCE / "native_probability_operator.py")],
                    input=json.dumps(operator_request).encode(), capture_output=True, timeout=45, check=False)
                operator = json.loads((output / "OPERATOR_RECEIPT.json").read_text())
                result = json.loads((output / "NATIVE_PROBABILITY_RESULTS.public.json").read_text())
                assert operator["entry_unchanged_after_execution"] and not operator["timed_out"]
                assert (output / "operator.stderr").read_bytes() == b""
                assert result["scientific_forwards"] == result["weight_writes"] == 0
                if variant == "success":
                    assert completed.returncode == operator["returncode"] == 0
                    assert result["all_groups_passed"] and result["group_count"] == 6
                    assert result["trace"]["work"]["array_loads_completed"] == 2
                    assert result["trace"]["work"]["exp_completed"] == 36
                else:
                    assert completed.returncode == operator["returncode"] == 1
                    assert result["status"] == "failed"
                    assert result["trace"]["work"].get("array_loads_attempted", 0) == 0
                    assert result["trace"]["work"]["exp_attempted"] == 0
                assert result["source_bindings_verified_before_execution"]
                assert result["source_bindings_verified_after_execution"]
                row.update(passed=True, subprocess_returncode=completed.returncode,
                           child_result_status=result["status"], trace=result["trace"], operator=operator)
        except Exception as error:
            row.update(error_type=type(error).__name__, error=str(error))
        rows.append(row)
    after = resource.getrusage(resource.RUSAGE_SELF)
    result = {"schema": "hepta.native_probability.cli_controls.v2", "cases": rows,
              "passed": sum(r["passed"] for r in rows), "total": 2, "all_passed": all(r["passed"] for r in rows),
              "reused_math_API_controls": 31, "math_API_controls_rerun": 0,
              "actual_research_NPZ_reads": 0, "actual_data_audit_executions": 0,
              "synthetic_operator_invocations": 2, "scientific_forwards": 0, "weight_writes": 0,
              "sources": [record(p) for p in sorted(SOURCE.glob("*.py"))],
              "cost": {"wall_seconds_after_imports": time.perf_counter() - started,
                       "cpu_user_seconds_self": after.ru_utime - before.ru_utime,
                       "cpu_system_seconds_self": after.ru_stime - before.ru_stime,
                       "peak_rss_self_kib": after.ru_maxrss}, "nested_costs_do_not_sum": True}
    target = out / "CLI_CONTROLS_V2.json"
    with target.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"passed": result["passed"], "total": 2, "all_passed": result["all_passed"], "cost": result["cost"]}))
    return 0 if result["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
