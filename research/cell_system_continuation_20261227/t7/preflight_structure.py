"""Structure and exact finite arithmetic only; no sampling, fit or native load."""
import ast
import copy
import hashlib
import json
import operator
from pathlib import Path
import runpy
import signal
import subprocess
import sys

from finite_checks import arithmetic_checks, finite_population_checks, require_reject, selector_checks
from memory_data import POPULATION, replay_batch, validate_training_family
from memory_math import feature_numerators
from t7_contract import CONTEXT_QUARTERS, LIMITS, ORDER, S, TASKS, native_protocol, validate_protocol

ROOT = Path(__file__).resolve().parent


def launcher_lifecycle_checks():
    namespace = runpy.run_path(str(ROOT / "cloud_template.py.in"), run_name="t7_launcher_structural_qualification")
    cleanup = namespace["settle_owned_child"]
    live = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(2)"],
                            start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        try:
            raise RuntimeError("Controlled non-timeout parent exception; no scientific code")
        except RuntimeError:
            pass
    finally:
        live_result = cleanup(live)
    assert live_result["exit_confirmed"] and live_result["kill_requested"]
    assert live_result["returncode"] == -signal.SIGKILL and not live_result["errors"]
    exited = subprocess.Popen([sys.executable, "-c", "raise SystemExit(7)"],
                              start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        exited.wait(timeout=3)
    finally:
        exited_result = cleanup(exited)
    assert exited_result["exit_confirmed"] and not exited_result["kill_requested"]
    assert exited_result["returncode"] == 7 and not exited_result["errors"]
    return {"local_structural_child_processes": 2, "live_child_after_controlled_exception": live_result,
            "already_exited_child": exited_result, "scientific_or_native_child_processes": 0,
            "scope": "Real local process lifecycle only; cloud payload, sampler and fit never invoked"}


def manual_family():
    """Hand-defined shape fixture with seed0; not any of the 24 experiment families."""
    blocks, visits = [], {}
    for number, task in enumerate(ORDER):
        visit = visits.get(task, 0)
        context = CONTEXT_QUARTERS[TASKS.index(task)]
        def make_row(index, split):
            u, v = POPULATION[index]
            return {"id": f"structure:{task}:{split}:{index}", "task": task, "split": split,
                    "u8": u, "v8": v, "context_quarter": context,
                    "x32": feature_numerators(u, v, context), "y512": 0}
        blocks.append({"block": number, "task": task, "visit": visit + 1,
                       "train": [make_row(index, "Train") for index in range(16 * visit, 16 * (visit + 1))],
                       "new_select": [make_row(index, "Select") for index in range(32, 40)] if not visit else []})
        visits[task] = visit + 1
    return {"seed": 0, "blocks": blocks}


def structure_checks(protocol):
    family = validate_training_family(manual_family())
    buffers, select, visits, selector_predictions = {}, {}, 0, 0
    for block in family["blocks"]:
        task = block["task"]
        if block["new_select"]:
            select[task] = block["new_select"]
        for step in range(2):
            batch, flags = replay_batch(block["block"], step, block["train"], buffers, task)
            assert len(batch) == 8 and len(flags) == 8
            assert all((row["task"] == task) == flag for row, flag in zip(batch, flags))
            visits += len(batch)
        buffers[task] = block["train"][-4:]
        assert all(len(rows) == 4 for rows in buffers.values())
        selector_predictions += 2 * sum(map(len, select.values()))
    assert visits == 128 and selector_predictions * 120 == protocol["expected_selector_example_predictions"]
    malformed = []
    changed = copy.deepcopy(family); changed["blocks"][0]["task"] = "D"; malformed.append(changed)
    changed = copy.deepcopy(family); changed["blocks"][4]["new_select"] = family["blocks"][0]["new_select"]; malformed.append(changed)
    changed = copy.deepcopy(family); changed["blocks"][0]["train"][1]["id"] = changed["blocks"][0]["train"][0]["id"]; malformed.append(changed)
    changed = copy.deepcopy(family); changed["blocks"][0]["train"][0]["y512"] = True; malformed.append(changed)
    changed = copy.deepcopy(family); changed["blocks"][0]["train"][0]["x32"][0] += 1; malformed.append(changed)
    for changed in malformed:
        require_reject(lambda: validate_training_family(changed))
    cases = {"replicate_seeds": protocol["replicate_seeds"][:-1], "context_quarters": [-4, -2, 2, 4],
             "task_order": list(reversed(ORDER)), "fast_updates_per_block": 3,
             "learning_rate_q32": S // 8, "parameter_bound_q32": False, "expected_native_calls": 23039,
             "delta_bound_q32": 4 * S - 1, "guard": {**protocol["guard"], "pooled_improvement_numerator": 0},
             "bootstrap": {**protocol["bootstrap"], "replicates": 10},
             "limits": {**LIMITS, "child_cpu_seconds": 999}, "new_train_per_block": 16.0}
    for key, value in cases.items():
        changed = copy.deepcopy(protocol); changed[key] = value
        require_reject(lambda: validate_protocol(changed))
    frozen = native_protocol(protocol)
    require_reject(lambda: operator.setitem(frozen, "learning_rate_q32", 1))
    return {"manual_shape_fixture_blocks": 8, "replay_query_visits_checked": visits,
            "selector_predictions_per_complete_stream": selector_predictions,
            "malformed_stream_rejections": len(malformed), "weakened_protocol_rejections": len(cases),
            "immutable_native_configuration_checked": True}


def main():
    protocol = validate_protocol(json.loads((ROOT / "PROTOCOL.json").read_text()))
    parsed = []
    for path in sorted(ROOT.rglob("*.py")) + [ROOT / "cloud_template.py.in"]:
        if "audited-source" in path.parts or any(part.startswith("preflight-") for part in path.parts):
            continue
        module = ast.parse(path.read_text(), filename=str(path))
        if any(isinstance(node, ast.ImportFrom) and node.module == "__future__" for node in ast.walk(module)):
            raise AssertionError("New Python must not import __future__")
        parsed.append(str(path.relative_to(ROOT)))
    template = ast.parse((ROOT / "cloud_template.py.in").read_text())
    declared = next(ast.literal_eval(node.value) for node in template.body if isinstance(node, ast.Assign)
                    and any(isinstance(target, ast.Name) and target.id == "LIMITS" for target in node.targets))
    assert declared == LIMITS
    identities = json.loads((ROOT / "REUSED_SOURCE_IDENTITIES.json").read_text())["copied_files"]
    for name, expected in identities.items():
        data = (ROOT / name).read_bytes()
        assert {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()} == expected
    grid, geometry = finite_population_checks()
    report = {"schema": "hepta.cell.T7.structural-preflight.v1", "passed": True,
              "ast_files": parsed, "geometry": geometry, "exact_arithmetic": arithmetic_checks(grid),
              "selector": selector_checks(), "structure": structure_checks(protocol),
              "launcher_lifecycle": launcher_lifecycle_checks(),
              "unchanged_native_source_files": len(identities),
              "science_training_or_assessment_runs": 0, "native_invocations": 0,
              "experiment_family_generation_runs": 0, "cloud_jobs": 0,
              "scope": "Hand-defined shape fixtures, full finite feature population, rational quadratic derivatives, integer oracle and identity checks"}
    from build_bundle import INPUTS
    report["source_identities"] = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                                    for name in INPUTS if name != "PRECHECK.json"}
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
