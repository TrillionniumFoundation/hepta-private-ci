"""Two fixed workloads, counterbalanced original/cache runs; exact parity gate."""
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time

ROOT = Path("/Users/qianqi/hepta-native-circuit-costs-5ff3")
ORIGINAL = Path("/Users/qianqi/hepta-native-circuit-5ff3/runs/fit-attempt01")
PINS = {
    "66231": "00cada4b0032a55aff2129a94ecfb612dcc8796b92e86a1230f3a3432d7d8e63",
    "66323": "d583b374d342269448ea0b88f6e05b4f0e66a7bf71b779074644ad7705abd60c",
}
ORDER = [("66231", "A", 1), ("66231", "B", 1),
         ("66231", "B", 2), ("66231", "A", 2),
         ("66323", "B", 1), ("66323", "A", 1),
         ("66323", "A", 2), ("66323", "B", 2)]
TIMING = {"elapsed_nanos", "complete_fit_elapsed_nanos",
          "fit_elapsed_nanos", "solver_elapsed_nanos"}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def logical(value):
    if isinstance(value, dict):
        return {key: logical(item) for key, item in value.items() if key not in TIMING}
    if isinstance(value, list):
        return [logical(item) for item in value]
    return value

def canonical(value):
    return json.dumps(logical(value), sort_keys=True, separators=(",", ":"), allow_nan=False)

assert len(sys.argv) == 4
binary, binary_pin, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
assert binary.is_absolute() and sha(binary) == binary_pin
out.mkdir()
records = []
status = {
    "schema": "hepta.native-sparse.cache-cost-comparison.v1",
    "status": "running", "binary_sha256": binary_pin,
    "source_commit": subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT / "source", text=True).strip(),
    "codex_rs_tree": subprocess.check_output(
        ["git", "rev-parse", "HEAD:codex-rs"], cwd=ROOT / "source", text=True).strip(),
    "platform": platform.platform(), "processor": platform.machine(),
    "logical_cpu_count": os.cpu_count(), "shared_host": True,
    "order": ORDER, "records": records, "fresh_rows": 0,
    "automatic_retry": False, "performance_replications_per_task_mode": 2,
    "backward_calls": 0, "external_model_calls": 0, "pouw": False,
}
(out / "INVOCATION.json").write_text(json.dumps(status, indent=2) + "\n")
for task, mode, iteration in ORDER:
    source = ORIGINAL / (task + "_fit.json")
    reference = ORIGINAL / ("model-" + task) / "model.json"
    assert sha(source) == PINS[task] and sha(binary) == binary_pin
    name = task + "-" + mode + str(iteration)
    destination = out / name
    command = [str(binary), "fit" if mode == "A" else "fit-cached",
               str(source), PINS[task], str(destination)]
    load_before = os.getloadavg()
    started = time.perf_counter_ns()
    with (out / (name + ".stdout")).open("xb") as stdout, \
         (out / (name + ".stderr")).open("xb") as stderr:
        with subprocess.Popen(command, stdout=stdout, stderr=stderr, close_fds=True) as child:
            reaped, wait_status, usage = os.wait4(child.pid, 0)
            assert reaped == child.pid
            child.returncode = os.waitstatus_to_exitcode(wait_status)
            returncode = child.returncode
    record = {
        "task": task, "mode": mode, "iteration": iteration, "command": command,
        "returncode": returncode, "native_wall_ns": time.perf_counter_ns() - started,
        "native_user_seconds": usage.ru_utime, "native_system_seconds": usage.ru_stime,
        "actual_child_maxrss_platform_units": usage.ru_maxrss,
        "host_load_before": load_before, "host_load_after": os.getloadavg(),
        "input_sha256": PINS[task], "binary_sha256": sha(binary),
        "stdout_sha256": sha(out / (name + ".stdout")),
        "stderr_sha256": sha(out / (name + ".stderr")),
    }
    records.append(record)
    (out / "RESULT.json").write_text(json.dumps(status, indent=2) + "\n")
    assert returncode == 0
    assert sha(source) == PINS[task] and sha(binary) == binary_pin
    comparison_start = time.perf_counter_ns()
    original = json.loads(reference.read_text())
    actual = json.loads((destination / "model.json").read_text())
    comparable = dict(actual)
    record["model_sha256"] = sha(destination / "model.json")
    record["reference_model_sha256"] = sha(reference)
    record["native_fit_calls"] = actual["native_fit_calls"]
    record["actual_training_wire"] = actual["training_wire"]
    record["actual_validation_wire"] = actual["validation_wire"]
    record["sum_fit_ns"] = sum(cost["fit_elapsed_nanos"]
                              for candidate in actual["candidates"] for cost in candidate["fit_costs"])
    record["sum_solver_ns"] = sum(cost["solver_elapsed_nanos"]
                                 for candidate in actual["candidates"] for cost in candidate["fit_costs"])
    record["complete_fit_elapsed_nanos"] = actual["complete_fit_elapsed_nanos"]
    if mode == "B":
        receipt = json.loads((destination / "CACHE_RECEIPT.json").read_text())
        record["cache_receipt_sha256"] = sha(destination / "CACHE_RECEIPT.json")
        record["cache_receipt"] = receipt
        assert receipt["fit_request_sha256"] == PINS[task]
        assert receipt["profile"] == "hepta.native-sparse.authenticated-observation-reuse.v1"
        assert receipt["authority_deny_all"] and not receipt["packet_domain_retyping"]
        assert receipt["actual_transport_calls"] == receipt["cache_entries"] * 4
        assert receipt["logical_observation_calls"] == receipt["cache_entries"] * 21
        assert receipt["duplicate_source_checks"] == receipt["cache_entries"]
        for phase in ["training", "validation"]:
            field = phase + "_wire"
            assert receipt["actual_" + field] == actual[field]
            assert receipt["logical_" + field]["elapsed_nanos"] == 0
            assert canonical(receipt["logical_" + field]) == canonical(original[field])
            assert actual[field]["bytes"] < original[field]["bytes"]
            comparable[field] = receipt["logical_" + field]
        record["logical_counters_match_frozen_baseline"] = True
    record["all_semantic_fields_exact"] = canonical(comparable) == canonical(original)
    record["comparison_ns"] = time.perf_counter_ns() - comparison_start
    (out / "RESULT.json").write_text(json.dumps(status, indent=2) + "\n")
    assert record["all_semantic_fields_exact"], "numeric/artifact/selection/counter mismatch"
    assert record["native_fit_calls"] == 168
    print(json.dumps(record), flush=True)
status["status"] = "complete"
status["total_native_fits"] = sum(record["native_fit_calls"] for record in records)
aggregates = []
for task in PINS:
    pair = {}
    for mode in ["A", "B"]:
        selected = [record for record in records if record["task"] == task and record["mode"] == mode]
        pair[mode] = {
            "runs": len(selected),
            "sum_wall_ns": sum(record["native_wall_ns"] for record in selected),
            "sum_cpu_seconds": sum(record["native_user_seconds"] + record["native_system_seconds"]
                                   for record in selected),
            "sum_actual_application_bytes": sum(record["actual_training_wire"]["bytes"] +
                                                record["actual_validation_wire"]["bytes"]
                                                for record in selected),
            "per_run_maxrss_platform_units": [record["actual_child_maxrss_platform_units"]
                                              for record in selected],
        }
    aggregates.append({
        "task": task, "modes": pair,
        "wall_ratio_original_over_cache": pair["A"]["sum_wall_ns"] / pair["B"]["sum_wall_ns"],
        "cpu_ratio_original_over_cache": pair["A"]["sum_cpu_seconds"] / pair["B"]["sum_cpu_seconds"],
        "actual_application_byte_reduction": 1 - pair["B"]["sum_actual_application_bytes"] /
                                              pair["A"]["sum_actual_application_bytes"],
    })
status["aggregates"] = aggregates
(out / "RESULT.json").write_text(json.dumps(status, indent=2) + "\n")
print(json.dumps({"status": "complete", "aggregates": aggregates}), flush=True)
