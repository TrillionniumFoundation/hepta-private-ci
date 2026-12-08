"""Frozen actual-kernel diagnostic; no training and no task-performance claim."""

from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import time
import traceback

import numpy as np

from gain import certificate, gru_gain, validate_state


ROOT = Path(__file__).resolve().parent
PLAN_SHA256 = "1712822b0d90b9489aa4a22368dff67b81bf7cf00993fd19347d1e17eb8b2c31"
MODEL_SHA256 = "d39e2b2aac855d256c2f0071932b89ce43df4b5a73054a7d9290dfb42ebb41f7"
SOURCE_FILES = {"models.py", "PLAN.json", "PLAN.sha256", "gain.py",
                "experiment.py", "test_gain.py"}


def read_plan():
    raw = (ROOT / "PLAN.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != PLAN_SHA256:
        raise ValueError("frozen plan identity changed")
    return json.loads(raw)


def pinned_inputs():
    manifest = json.loads((ROOT / "PRE_EXECUTION_SOURCE_MANIFEST.json").read_text())
    if set(manifest) != SOURCE_FILES:
        raise ValueError("complete frozen source inventory required")
    for name, expected in manifest.items():
        raw = (ROOT / name).read_bytes()
        if len(raw) != expected["bytes"] or hashlib.sha256(raw).hexdigest() != expected["sha256"]:
            raise ValueError("pre-execution source changed: " + name)
    plan = read_plan()
    if hashlib.sha256((ROOT / "models.py").read_bytes()).hexdigest() != MODEL_SHA256:
        raise ValueError("actual Hepta numerical source identity changed")
    if plan["source_sha256"] != MODEL_SHA256 or np.__version__ != plan["numpy"]:
        raise ValueError("use the frozen source and NumPy version")
    if plan["training_steps"] != 0:
        raise ValueError("this protocol does not run training")
    spec = importlib.util.spec_from_file_location("hepta_pinned_model", ROOT / "models.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return plan, module


def control_model(module, kind, hidden, recurrent=None, decay=None, plan=None):
    plan = read_plan() if plan is None else plan
    dims = plan["model_dimensions"]
    model = module.Model(kind, dims["input"], dims["action"], dims["output"],
                         hidden, plan["initialization_seed"])
    if recurrent is not None:
        for name in ("Wz", "Uz", "bz", "Wr", "Ur", "br", "Wn", "bn"):
            model.params[name].fill(0.0)
        model.params["Un"][:] = np.asarray(recurrent, dtype=np.float64)
    if decay is not None:
        model.params["Wx"].fill(0.0)
        model.params["bx"].fill(0.0)
        model.params["decay"].fill(decay)
    return model


def write_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    temporary.replace(path)


def parameter_snapshot(model, directory):
    directory.mkdir()
    entries = {}
    for name, value in sorted(model.params.items()):
        array = np.asarray(value)
        raw = array.tobytes(order="C")
        filename = name + ".bin"
        (directory / filename).write_bytes(raw)
        entries[name] = {"file": filename, "shape": list(array.shape),
                         "dtype": array.dtype.str, "order": "C", "bytes": len(raw),
                         "sha256": hashlib.sha256(raw).hexdigest()}
        write_json(directory / "parameters.json",
                   {"config": model.config, "training_steps": model.steps, "parameters": entries})
    return {"directory": directory.name, "config": model.config,
            "training_steps": model.steps, "parameters": entries,
            "manifest_sha256": hashlib.sha256((directory / "parameters.json").read_bytes()).hexdigest()}


def trace(model, initial, steps, path, meter):
    row = {"initial": initial, "requested_steps": steps, "states": [],
           "status": "STARTED", "observe_attempted": 0, "observe_completed": 0,
           "validated_steps": 0}
    started = time.perf_counter()
    try:
        state = {"fast": np.array([initial], dtype=np.float64)}
        row["states"].append(validate_state(state, model.h).tolist()[0])
        for index in range(steps):
            row["observe_attempted"] += 1
            meter["observe_attempted"] += 1
            row["last_attempted_step"] = index + 1
            state = model.observe(np.zeros((1, model.d)), state)
            row["observe_completed"] += 1
            meter["observe_completed"] += 1
            row["states"].append(validate_state(state, model.h).tolist()[0])
            row["validated_steps"] += 1
            meter["validated_steps"] += 1
        row["status"] = "COMPLETED"
    except Exception as error:
        row["status"] = "FAILED"
        row["error"] = {"type": type(error).__name__, "message": str(error),
                        "traceback": traceback.format_exc()}
    finally:
        row["wall_seconds"] = time.perf_counter() - started
        write_json(path, row)
    return row


def run(output):
    wall, cpu = time.perf_counter(), time.process_time()
    plan, module = pinned_inputs()
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    meter = {"observe_attempted": 0, "observe_completed": 0, "validated_steps": 0,
             "models_constructed": 0}
    report = {"schema": plan["schema"], "status": "STARTED",
              "plan_sha256": PLAN_SHA256, "source_sha256": MODEL_SHA256,
              "pre_execution_manifest_sha256": hashlib.sha256(
                  (ROOT / "PRE_EXECUTION_SOURCE_MANIFEST.json").read_bytes()).hexdigest(),
              "python": platform.python_version(), "numpy": np.__version__,
              "cases": [], "execution_counts": meter, "training_steps": 0,
              "decoder_or_action_head_calls": 0, "real_task_families": 0,
              "rsi_success_claim": False, "production_adoption": False}
    for case in plan["cases"]:
        row = {"name": case["name"], "status": "STARTED", "training_steps": 0}
        report["cases"].append(row)
        directory = output / case["name"]
        directory.mkdir()
        try:
            if case["kind"] == "diag_ssm":
                row["decay_cases"] = []
                for index, decay in enumerate(case["decays"]):
                    actual = control_model(module, case["kind"], case["hidden"],
                                           decay=decay, plan=plan)
                    meter["models_constructed"] += 1
                    sub = {"decay": decay, "parameters": parameter_snapshot(
                        actual, directory / ("parameters-" + str(index))),
                        "executed_alpha": module.sigmoid(actual.params["decay"]).tolist()}
                    row["decay_cases"].append(sub)
                    sub["traces"] = [trace(actual, initial, case["steps"],
                        directory / ("trace-" + str(index) + "-" + str(i) + ".json"), meter)
                        for i, initial in enumerate(case["initial_states"])]
                    sub["all_traces_completed"] = all(t["status"] == "COMPLETED" for t in sub["traces"])
                    if sub["all_traces_completed"]:
                        states = [t["states"] for t in sub["traces"]]
                        sub["final_distance"] = abs(states[0][-1][0] - states[1][-1][0])
                row["expected_checks_passed"] = all(
                    s["all_traces_completed"] for s in row["decay_cases"])
                saturated = next(s for s in row["decay_cases"] if s["decay"] == 50.0)
                row["expected_checks_passed"] &= (
                    saturated["executed_alpha"] == [1.0] and
                    all(t["states"] and all(state == t["initial"] for state in t["states"])
                        for t in saturated["traces"]))
            else:
                if case.get("zero_gates", False) != ("Un" in case):
                    raise ValueError("plan gate setting and recurrent control differ")
                model = control_model(module, case["kind"], case["hidden"],
                                      case.get("Un"), plan=plan)
                meter["models_constructed"] += 1
                row["parameters"] = parameter_snapshot(model, directory / "parameters")
                row["certificate"] = certificate(gru_gain(model), case["weights"],
                                                  case.get("kappa", "999/1000"))
                row["traces"] = [trace(model, initial, case["steps"],
                    directory / ("trace-" + str(i) + ".json"), meter)
                    for i, initial in enumerate(case.get("initial_states", []))]
                complete = all(t["status"] == "COMPLETED" for t in row["traces"])
                if case["name"] == "untouched_initialization":
                    row["expected_checks_passed"] = (
                        row["certificate"]["meaning"] == "inconclusive")
                elif case["name"] == "scalar_bistable":
                    row["expected_checks_passed"] = False
                    row["analytic_derivative_at_zero"] = "3/2"
                    row["analytic_nonzero_fixed_points"] = "unique positive a in (3/4,1), and -a"
                    if complete:
                        values = row["traces"][0]["states"]
                        row["observed_first_step_gain"] = values[1][0] / values[0][0]
                        row["expected_checks_passed"] = (
                            not row["certificate"]["passes"] and
                            row["observed_first_step_gain"] > 1.0)
                else:
                    row["expected_checks_passed"] = complete and row["certificate"]["passes"]
                    if complete:
                        states = [t["states"] for t in row["traces"]]
                        weights = np.array(case["weights"], dtype=float)
                        errors = np.max(np.abs(np.asarray(states[0]) - np.asarray(states[1])) / weights, axis=1)
                        envelopes = errors[0] * float(Fraction(case["kappa"])) ** np.arange(case["steps"] + 1)
                        row.update(weighted_errors=errors.tolist(),
                                   ideal_real_map_envelope=envelopes.tolist(),
                                   finite_float_max_excess=float(np.max(errors - envelopes)))
            row["status"] = "COMPLETED" if row["expected_checks_passed"] else "FAILED"
        except Exception as error:
            row["status"] = "FAILED"
            row["expected_checks_passed"] = False
            row["error"] = {"type": type(error).__name__, "message": str(error),
                            "traceback": traceback.format_exc()}
        finally:
            write_json(directory / "case.json", row)
            write_json(output / "report.json", report)
    report.update(
        status="COMPLETED" if all(row["status"] == "COMPLETED" for row in report["cases"]) else "FAILED",
        all_expected_checks_passed=all(row.get("expected_checks_passed", False) for row in report["cases"]),
        actual_observe_calls=meter["observe_attempted"],
        metered_body_wall_seconds=time.perf_counter() - wall,
        metered_body_cpu_seconds=time.process_time() - cpu,
        meter_scope="input/source verification, module import, controls, parameter bytes, traces and partial reports; excludes interpreter startup and final report write",
        counting_semantics="attempted counts each observe invocation; completed counts normal returns even if state validation fails; validated_steps counts accepted next states",
    )
    write_json(output / "report.json", report)
    print(json.dumps({"output": str(output), "status": report["status"],
                      "cases": len(report["cases"]), "execution_counts": meter,
                      "training_steps": 0, "wall_seconds": report["metered_body_wall_seconds"]}))
    return report


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.output)
    raise SystemExit(0 if result["status"] == "COMPLETED" else 1)
