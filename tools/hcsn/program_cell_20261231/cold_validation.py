"""Compare a separate numerical consumer with previously recorded full traces."""
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import sys
import time

from .evaluation import write_json


def cold_validate(variants, output, check, native_builds=None):
    scenarios = json.loads((output / "SCENARIOS.json").read_text())
    names = list(variants)
    directories = {} if native_builds is None else json.loads(Path(native_builds).read_text())
    if native_builds is not None and (type(directories) is not dict or set(directories) != set(names)
            or any(type(path) is not str or not path for path in directories.values())):
        raise ValueError("native build map must cover all variants without fallback")
    runtime_names = ["numeric.py", "cold_consumer.py"]
    if native_builds is not None:
        runtime_names.append("object_tasks/hia_integer.py")
    runtime_sources = {name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
                       for name in runtime_names}
    request = dict(schema="hepta.program-cell.cold-request.v1",
        artifacts=[dict(file=name + ".weights.json", sha256=variants[name].identity) for name in names],
        sequences=[scenario["events"] for scenario in scenarios],
        native_builds=[directories.get(name) for name in names], runtime_sources=runtime_sources)
    request_path = output / "COLD_REQUEST.json"
    write_json(request_path, request)
    command = [sys.executable, "-m", "tools.hcsn.program_cell_20261231.cold_consumer",
               "--request", str(request_path), "--output", str(output / "cold")]
    started = time.perf_counter()
    process = dict(command=command, timeout_seconds=120, completed=False)
    try:
        result = subprocess.run(command, cwd=Path(__file__).resolve().parents[3],
                                capture_output=True, timeout=120, check=False)
        (output / "COLD_STDOUT.txt").write_bytes(result.stdout)
        (output / "COLD_STDERR.txt").write_bytes(result.stderr)
        process.update(completed=True, returncode=result.returncode)
    except subprocess.TimeoutExpired as error:
        (output / "COLD_STDOUT.txt").write_bytes(error.stdout or b"")
        (output / "COLD_STDERR.txt").write_bytes(error.stderr or b"")
        process.update(error="timeout", actual_calls="unknown; partial output retained")
    finally:
        process["wall_seconds"] = time.perf_counter() - started
        write_json(output / "COLD_PROCESS.json", process)
    check("cold_process_completed_successfully", process.get("returncode") == 0)
    receipt_path = output / "cold" / "RECEIPT.json"
    receipt = json.loads(receipt_path.read_text()) if receipt_path.is_file() else None
    check("cold_receipt_passed", receipt is not None and receipt.get("status") == "passed")
    if process.get("returncode") != 0 or receipt is None or receipt.get("status") != "passed":
        return dict(process=process, receipt=receipt, compared_rows=0, mismatch_rows=None)
    check("cold_request_identity", receipt["request_sha256"] == hashlib.sha256(request_path.read_bytes()).hexdigest())
    check("cold_source_identity", receipt["runtime_sources"] == runtime_sources)
    check("cold_source_identity_after", receipt["runtime_sources_after"] == runtime_sources)
    check("cold_weight_identities", receipt["artifact_sha256"] == [variants[name].identity for name in names])
    check("cold_imports_no_task_modules", receipt["imported_task_modules"] == [])
    scenario_indices = {scenario["name"]: index for index, scenario in enumerate(scenarios)}
    compared, mismatches, examples = 0, 0, []
    with gzip.open(output / "TRAJECTORIES.jsonl.gz", "rt") as warm_stream, gzip.open(
            output / "cold" / "TRAJECTORIES.jsonl.gz", "rt") as cold_stream:
        for warm_line, cold_line in itertools.zip_longest(warm_stream, cold_stream):
            match = warm_line is not None and cold_line is not None
            if match:
                warm, cold = json.loads(warm_line), json.loads(cold_line)
                expected = {key: warm[key] for key in ("index", "event", "state_before", "actual", "native")}
                expected.update(sequence_index=scenario_indices[warm["scenario"]],
                                artifact_index=names.index(warm["variant"]))
                match = cold == expected
            compared += 1
            mismatches += not match
            if not match and len(examples) < 16:
                examples.append(dict(row=compared, warm=warm_line, cold=cold_line))
    expected_rows = len(names) * sum(len(scenario["events"]) for scenario in scenarios)
    check("cold_complete_trace_equivalence", mismatches == 0 and compared == expected_rows == receipt["rows"])
    calls = receipt["calls"]
    check("cold_complete_numeric_accounting", calls["numeric_attempted"] == calls["numeric_completed"] == expected_rows)
    expected_native = 0 if native_builds is None else expected_rows
    check("cold_complete_native_accounting", calls["native_attempted"] == calls["native_completed"] == expected_native)
    report = dict(process=process, receipt=receipt, compared_rows=compared,
                  mismatch_rows=mismatches, mismatch_examples=examples)
    write_json(output / "COLD_VALIDATION.json", report)
    return report
