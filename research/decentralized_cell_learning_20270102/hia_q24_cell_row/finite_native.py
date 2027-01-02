"""Exercise the frozen Q24 ELF with the existing owned native runner.

This explicit research invocation does not change an installed HIA profile,
make a serialized receipt an authority grant, or adopt a Cell artifact.
"""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import platform
import signal
import sys
import time
import traceback


S = 1 << 24
PROOF_SHA256 = "815a22c5078a012b8c87a736b061dcc597bc1eb0f11c5eb8850a0df0d1ef4cb2"
WORKLOAD_SHA256 = "b3801dd25c34931ee24f3ae0614c7e07deddf775ab7fa91e9112fdefed69f334"
RUNNER_SHA256 = "1d2961b04d8d49d3bacd0cc568710bf9004a52fa8e934c8be6af1f6e95e174e1"
NATIVE_BUDGET_MS = 60000
MEMORY_BYTES = 512 * 1024 * 1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def py_identity(folder):
    return {str(p.relative_to(folder)): digest(p.read_bytes())
            for p in sorted(folder.rglob("*.py"))
            if "__pycache__" not in p.parts}


def reference(case):
    words = case["arguments"]
    assert case["function"] == "cell_row" and len(words) == 5
    assert all(type(word) is int and 0 <= word < 1 << 64 for word in words)
    x0, x1, w0, w1, b = words
    valid = (x0 <= 8*S and x1 <= 8*S and w0 <= S//2 and w1 <= S//2
             and w0+w1 <= S//2 and b <= 4*S)
    if not valid:
        return {"status": "trapped"}
    product = w0*x0 + w1*x1
    answer = product//S + b
    assert 0 <= product <= 4*S*S and 0 <= answer <= 8*S
    return {"status": "returned", "values": [answer]}


def main():
    if sys.flags.optimize:
        raise SystemExit("E_Q24_ASSERTIONS_REQUIRED: run without -O or -OO")
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True, type=Path)
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    clock = time.monotonic_ns()
    source = Path(__file__).read_bytes()
    output = root / "finite-001"
    output.mkdir(exist_ok=False)
    (output / "source.py").write_bytes(source)
    scratch = output / "scratch"
    scratch.mkdir(mode=0o700)

    manifest = json.loads((root / "INPUT_MANIFEST.json").read_bytes())
    inputs = {}
    for row in manifest["files"]:
        data = (root / "inputs" / row["file"]).read_bytes()
        assert len(data) == row["bytes"] and digest(data) == row["sha256"]
        inputs[row["file"]] = data
    proof_bytes = (root / "proof-001/RESULT.json").read_bytes()
    assert digest(proof_bytes) == PROOF_SHA256
    proof = json.loads(proof_bytes)
    positive = proof["cases"][0]
    assert positive["name"] == "positive"
    assert positive["actual"] == "smt_validated"
    assert positive["validation"]["ok"] and positive["validation"]["complete"]
    assert positive["final_sha256"] == digest(inputs["positive.so"])
    assert positive["object_sha256"] == digest(inputs["positive.o"])
    assert positive["input_core_sha256"] == digest(inputs["positive.core.json"])
    assert proof["candidate_checker_unchanged"] and proof["installed_source_unchanged"]

    snapshot = root / "checker_snapshot"
    before = py_identity(snapshot / "hepta")
    installed = Path(manifest["installed_package"])
    installed_before = py_identity(installed)
    sys.path.insert(0, str(snapshot))
    from hepta import hia_agent_runner as runner
    assert Path(runner.__file__).resolve() == snapshot / "hepta/hia_agent_runner.py"
    assert digest(Path(runner.__file__).read_bytes()) == RUNNER_SHA256
    assert sys.flags.dont_write_bytecode and sys.platform == "linux"
    assert platform.machine() == "x86_64"

    core = json.loads(inputs["positive.core.json"])
    function, = core["functions"]
    assert function["name"] == "cell_row"
    assert [p["name"] for p in function["params"]] == ["x0", "x1", "w0", "w1", "b"]
    signatures = {"cell_row": {
        "params": [p["type"] for p in function["params"]],
        "returns": function["returns"],
    }}
    assert signatures == {"cell_row": {"params": ["u64"]*5, "returns": ["u64"]}}
    assert digest(inputs["workload.json"]) == WORKLOAD_SHA256
    workload = json.loads(inputs["workload.json"])
    cases = workload["cases"]
    warmup, repetitions = workload["warmup_iterations"], workload["repetitions"]
    assert workload["schema"] == "hepta.hia.agent.workload.v1"
    assert warmup == 1 and repetitions == 8 and len(cases) == 113
    assert len({tuple(case["arguments"]) for case in cases}) == 113
    for case in cases:
        assert case["expected"] == reference(case)
    valid = [(i, case) for i, case in enumerate(cases)
             if case["expected"]["status"] == "returned"]
    invalid = [(i, case) for i, case in enumerate(cases)
               if case["expected"]["status"] == "trapped"]
    assert len(valid) == 100 and len(invalid) == 13
    records = []
    errors = []
    execution_started = time.monotonic_ns()
    deadline = execution_started + NATIVE_BUDGET_MS * 1_000_000

    def run(name, selected, n_warmup, n_repetitions, indices, iteration=None):
        remaining_ms = max(0, (deadline - time.monotonic_ns()) // 1_000_000)
        record = {"name": name, "original_case_indices": indices,
                  "iteration": iteration, "timeout_ms": remaining_ms,
                  "warmup": n_warmup, "repetitions": n_repetitions}
        try:
            record["result"] = runner.run_native_batch(
                inputs["positive.so"], signatures, selected,
                warmup=n_warmup, repetitions=n_repetitions,
                timeout_ms=remaining_ms, memory_bytes=MEMORY_BYTES,
                _temporary_root=scratch,
            )
        except Exception as exc:
            record["exception"] = {"type": type(exc).__name__, "text": str(exc),
                                   "traceback": traceback.format_exc()}
        records.append(record)
        save(output / (name + ".json"), record)
        return record.get("result", {})

    result = run("valid_batch", [case for _, case in valid], warmup,
                 repetitions, [index for index, _ in valid])
    report = result.get("report") or {}
    valid_ok = (result.get("status") == "returned"
                and result.get("termination_confirmed") is True
                and result.get("returncode") == 0
                and report.get("complete") is True
                and report.get("completed_cases") == 100
                and report.get("measured_calls") == 800)
    rows = report.get("observations", [])
    valid_ok &= (len(rows) == 100 and all(
        row.get("status") == "returned" and row.get("mismatch") is False
        and row.get("values") == case["expected"]["values"]
        for row, (_, case) in zip(rows, valid)))
    if not valid_ok:
        errors.append("positive valid-case batch did not complete exactly")
    trap_outcomes = []
    for index, case in invalid:
        for iteration in range(warmup + repetitions):
            if time.monotonic_ns() >= deadline:
                errors.append("the original global native deadline was exhausted")
                break
            result = run(f"trap_{index:03d}_{iteration:02d}", [case], 0, 1,
                         [index], "warmup" if iteration < warmup else "measured")
            ok = (result.get("status") == "trapped"
                  and result.get("termination_confirmed") is True
                  and result.get("started") is True
                  and result.get("returncode") == -signal.SIGABRT)
            trap_outcomes.append(ok)
            if not ok:
                errors.append(f"invalid case {index} iteration {iteration} did not trap")
        if time.monotonic_ns() >= deadline:
            break

    native_elapsed_ns = time.monotonic_ns() - execution_started
    unchanged = (py_identity(snapshot / "hepta") == before
                 and py_identity(installed) == installed_before
                 and Path(__file__).read_bytes() == source
                 and (root / "proof-001/RESULT.json").read_bytes() == proof_bytes
                 and all((root / "inputs" / name).read_bytes() == data
                         for name, data in inputs.items()))
    complete = (valid_ok and len(trap_outcomes) == 117
                and all(trap_outcomes) and not errors and unchanged
                and native_elapsed_ns <= NATIVE_BUDGET_MS * 1_000_000)
    summary = {
        "schema": "hepta.q24_cell_row.finite_native.v1",
        "started_at_utc": started,
        "finished_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "source_sha256": digest(source), "proof_sha256": PROOF_SHA256,
        "workload_sha256": WORKLOAD_SHA256,
        "native_sha256": digest(inputs["positive.so"]),
        "runner_sha256": RUNNER_SHA256,
        "python": platform.python_version(), "platform": platform.platform(),
        "warmup": warmup, "repetitions": repetitions,
        "unique_valid_inputs": 100, "unique_invalid_inputs": 13,
        "valid_batch_ok": valid_ok, "valid_measured_calls": report.get("measured_calls"),
        "valid_warmup_calls": 100 if valid_ok else None,
        "invalid_owned_invocations": len(trap_outcomes),
        "invalid_expected_traps_observed": sum(trap_outcomes),
        "trap_execution_scope": "Each invalid input uses one disposable process per warmup/repetition; a native abort has no return-value report or call-only timing.",
        "all_source_and_input_bytes_unchanged": unchanged,
        "native_budget_ms": NATIVE_BUDGET_MS, "memory_bytes_per_child": MEMORY_BYTES,
        "native_elapsed_ns": str(native_elapsed_ns),
        "total_elapsed_ns": str(time.monotonic_ns() - clock),
        "valid_batch_timing": {"total_native_ns": report.get("total_native_ns"),
                               "timing_scope": report.get("timing_scope")},
        "all_original_cases_completed": complete,
        "errors": errors, "records": records,
        "negative_artifact_executed": False,
        "connected_profile_or_objective_modified": False,
        "connected_hia_evaluate_qualification": False,
        "training_or_adoption_performed": False,
        "baseline_performance_comparison_performed": False,
        "external_costs_complete": False,
        "net_benefit_claimed": False,
    }
    save(output / "RESULT.json", summary)
    print(json.dumps({key: summary[key] for key in (
        "all_original_cases_completed", "valid_batch_ok", "valid_measured_calls",
        "invalid_owned_invocations", "invalid_expected_traps_observed",
        "native_elapsed_ns", "total_elapsed_ns", "all_source_and_input_bytes_unchanged",
        "errors",
    )}), flush=True)
    return 0 if complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
