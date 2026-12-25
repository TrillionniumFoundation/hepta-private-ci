"""One frozen, bounded campaign; no optimizer or recurrent parameter updates."""

import hashlib
import json
import platform
from pathlib import Path
import resource
import sys
import time
import traceback

import numpy as np

from eligibility import HEADS, flatten, forward_sensitivities, independent_loss, parameter_layout

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "source/scripts"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def write_arrays(path, arrays):
    with path.open("xb") as stream:
        np.savez_compressed(stream, **arrays)


class Meter:
    """Count actual method calls and audit gates throughout all FD perturbations."""

    def __init__(self, model, totals, budget):
        self.model, self.totals, self.budget = model, totals, budget
        self.calls = {}
        self.domain = {"sigmoid_max_abs": 0.0, "tanh_max_abs": 0.0,
                       "logit_span": 0.0, "sigmoid_saturated": 0, "tanh_saturated": 0}
        for name in ("forward", "_step", "_head", "loss_and_grads", "fit_step"):
            function = getattr(model, name)

            def counted(*args, _name=name, _function=function, **kwargs):
                counter = self.calls.setdefault(_name, {"attempted": 0, "completed": 0})
                counter["attempted"] += 1
                self.totals[_name] = self.totals.get(_name, 0) + 1
                if _name == "fit_step":
                    raise RuntimeError("optimizer execution is outside the frozen budget")
                limit = {"forward": "maximum_model_forward_calls", "_step": "maximum_actual_step_calls"}.get(_name)
                if limit and self.totals[_name] > budget[limit]:
                    raise RuntimeError("frozen actual operator-call budget exceeded")
                result = _function(*args, **kwargs)
                counter["completed"] += 1
                if _name == "_step":
                    self.audit_step(result[1])
                if _name == "_head":
                    logits, (features, hidden) = result
                    self.record("tanh", features @ model.params["Wh"] + model.params["bh"], hidden)
                    self.domain["logit_span"] = max(self.domain["logit_span"], float(np.ptp(logits, axis=1).max()))
                return result

            setattr(model, name, counted)

    def record(self, name, preactivation, value):
        if not np.isfinite(preactivation).all() or not np.isfinite(value).all():
            raise FloatingPointError("nonfinite actual gate in domain audit")
        self.domain[name + "_max_abs"] = max(self.domain[name + "_max_abs"], float(np.abs(preactivation).max()))
        saturated = (value == 0) | (value == 1) if name == "sigmoid" else np.abs(value) == 1
        self.domain[name + "_saturated"] += int(saturated.sum())

    def audit_step(self, item):
        model, p = self.model, self.model.params
        if model.kind == "gru":
            x, previous, z, r, n = item
            for gate, value in (("z", z), ("r", r)):
                self.record("sigmoid", x @ p["W" + gate] + previous @ p["U" + gate] + p["b" + gate], value)
            self.record("tanh", x @ p["Wn"] + (r * previous) @ p["Un"] + p["bn"], n)
        elif model.kind == "diag_ssm":
            x, _, n, alpha = item
            self.record("sigmoid", p["decay"], alpha)
            self.record("tanh", x @ p["Wx"] + p["bx"], n)
        else:
            u, dt, f1, f2, gate = item
            self.record("tanh", u @ p["Wf1"] + p["bf1"], f1)
            self.record("tanh", u @ p["Wf2"] + p["bf2"], f2)
            self.record("sigmoid", (u @ p["Wta"] + p["bta"]) * dt + u @ p["Wtb"] + p["btb"], gate)


def build_case(spec, plan):
    from hepta_pred1.models import Model
    from hepta_cells.cfc import CfCModel

    cls = CfCModel if spec["kind"] == "cfc" else Model
    model = cls(spec["kind"], spec["input"], spec["action"], spec["output"], spec["hidden"], spec["seed"])
    if spec["mode"].startswith("analytic"):
        for value in model.params.values():
            value.fill(0)
        model.params["Wh"][:] = plan["analytic"]["Wh"]
        model.params["Wy"][:] = plan["analytic"]["Wy"]
        if spec["mode"] == "analytic_cross":
            model.params["Un"][:] = plan["analytic"]["gru_Un"]
        x = np.zeros((spec["batch"], spec["time"], spec["input"]))
        action = np.zeros((spec["batch"], spec["action"]))
        allowed = np.zeros((spec["batch"], spec["output"]), dtype=bool)
        allowed[:, spec["target"]] = True
        weights = np.ones(spec["batch"])
    else:
        data = plan["ordinary_data"]
        rng = np.random.default_rng(spec["data_seed"])
        x = rng.normal(0, data["input_std"], (spec["batch"], spec["time"], spec["input"]))
        x[:, :, -1] = data["elapsed_seconds"]
        action = rng.normal(0, data["action_std"], (spec["batch"], spec["action"]))
        allowed = np.array(data["allowed_masks"], dtype=bool)
        weights = np.array(data["sample_weights"])
        if spec["mode"] == "diagonal_recurrent":
            for name in ("Uz", "Ur", "Un"):
                model.params[name][:] = np.diag(np.diag(model.params[name]))
    assert allowed.shape == (spec["batch"], spec["output"])
    return model, x, action, allowed, weights


def error_metrics(candidate, reference):
    if not np.isfinite(candidate).all() or not np.isfinite(reference).all():
        return {"finite": False, "max_abs": None, "relative_l2": None, "cosine": None}
    difference = candidate - reference
    norm, other = np.linalg.norm(reference), np.linalg.norm(candidate)
    return {"finite": True, "max_abs": float(np.abs(difference).max()),
            "relative_l2": float(np.linalg.norm(difference) / norm) if norm else None,
            "cosine": float(candidate @ reference / (other * norm)) if other and norm else None}


def finite_differences(model, coordinates, x, action, allowed, weights, scales, record):
    results = np.full((len(scales), len(coordinates)), np.nan)
    record["finite_difference"] = results
    for grid, scale in enumerate(scales):
        for column, (key, index) in enumerate(coordinates):
            original = model.params[key][index].copy()
            step = scale * max(1.0, abs(float(original)))
            try:
                model.params[key][index] = original + step
                upper = independent_loss(model.forward(x, action), allowed, weights)[0]
                model.params[key][index] = original - step
                lower = independent_loss(model.forward(x, action), allowed, weights)[0]
                results[grid, column] = (upper - lower) / (2 * step)
            finally:
                model.params[key][index] = original
    return results


def run_case(spec, plan, output, totals):
    directory = output / spec["id"]
    directory.mkdir()
    result = {"id": spec["id"], "attempted": True, "completed": False, "passed": False}
    arrays, trace, meter, fd_forward_before = {}, {}, None, None
    try:
        model, x, action, allowed, weights = build_case(spec, plan)
        parameters = {name: value.copy() for name, value in model.params.items()}
        parameter_hashes = {name: {"shape": list(value.shape), "dtype": str(value.dtype),
                                  "raw_sha256": digest(value.tobytes())} for name, value in parameters.items()}
        write_arrays(directory / "parameters.npz", parameters)
        write_arrays(directory / "inputs.npz", {"x": x, "action": action, "allowed": allowed, "weights": weights})
        write_json(directory / "parameters.json", parameter_hashes)
        result["parameter_digest"] = digest(json.dumps(parameter_hashes, sort_keys=True).encode())
        result["label_free_input_digest"] = digest(x.tobytes() + action.tobytes() + weights.tobytes())
        meter = Meter(model, totals, plan["budget"])
        _, coordinates = parameter_layout(model.params, model.params)
        encoder_columns = [i for i, (key, _) in enumerate(coordinates) if key not in HEADS]
        head_columns = [i for i, (key, _) in enumerate(coordinates) if key in HEADS]
        started = time.perf_counter()
        stock_loss, stock = model.loss_and_grads(x, action, allowed, weights)
        if not np.isfinite(stock_loss):
            raise FloatingPointError("production loss is nonfinite")
        stock_wall = time.perf_counter() - started
        arrays["bptt"] = flatten(stock, coordinates)
        cached_bytes = sum(value.nbytes for item in model._cache[0] for value in item)
        independent = independent_loss(model.forward(x, action), allowed, weights)[0]

        def record_step(time_index, state, jacobian, direct, exact, local, compressed):
            for key, value in {"state": state["fast"], "J": jacobian, "B": direct, "exact": exact, "local": local}.items():
                trace[f"t{time_index:03}_{key}"] = value.copy()
            if compressed is not None:
                trace[f"t{time_index:03}_compressed"] = compressed.copy()

        started = time.perf_counter()
        forward = forward_sensitivities(model, x, action, allowed, weights, record_step)
        forward_wall = time.perf_counter() - started
        arrays["teacher"] = forward["teacher"]
        arrays["terminal_exact"] = forward["terminal_exact"]
        result["eligibility_digest"] = digest(forward["terminal_exact"].tobytes())
        for arm, gradient in forward["gradients"].items():
            arrays[arm] = flatten(gradient, coordinates)
        started = time.perf_counter()
        fd_forward_before = meter.calls["forward"]["completed"]
        finite = finite_differences(model, coordinates, x, action, allowed, weights,
                                    plan["independent_oracle"]["relative_steps"], arrays)
        finite_wall = time.perf_counter() - started
        tolerance = plan["tolerances"]
        close = lambda a, b: bool(np.allclose(a, b, atol=tolerance["analytic_vs_bptt_atol"], rtol=tolerance["analytic_vs_bptt_rtol"]))
        checks = {"source_loss_matches_independent": close(stock_loss, independent),
                  "forward_loss_matches_stock": close(forward["loss"], stock_loss),
                  "exact_full_gradient_matches_bptt": close(arrays["exact"], arrays["bptt"]),
                  "finite_difference_all_three_grids": all(np.allclose(row, arrays["bptt"], atol=tolerance["finite_difference_atol"], rtol=tolerance["finite_difference_rtol"]) for row in finite),
                  "unchanged_parameters": all(value.tobytes() == parameters[name].tobytes() for name, value in model.params.items()),
                  "zero_optimizer_steps": model.steps == 0}
        if spec["kind"] == "diag_ssm" or spec["mode"] == "diagonal_recurrent" or spec["time"] == 1:
            checks["diagonal_transport_positive"] = close(arrays["local"], arrays["bptt"])
        if "compressed" in arrays:
            checks["compressed_diag_positive"] = close(arrays["compressed"], arrays["bptt"])
        if spec["id"] == "gru_cross_two_step":
            index = coordinates.index(("bn", (0,)))
            checks["analytic_cross_gradient_minus_quarter"] = close(arrays["bptt"][index], -0.25)
            checks["analytic_local_missing_cross_term"] = close(arrays["local"][index], 0.0)
            checks["analytic_teacher"] = close(forward["teacher"], [[0.0, -1.0]])
        domain = plan["domain"]
        checks["moderate_domain_all_actual_calls"] = (
            meter.domain["sigmoid_max_abs"] < domain["sigmoid_abs_envelope"]
            and meter.domain["tanh_max_abs"] < domain["tanh_abs_envelope"]
            and meter.domain["logit_span"] < domain["logit_span_envelope"]
            and meter.domain["sigmoid_saturated"] == meter.domain["tanh_saturated"] == 0)
        checks = {name: bool(value) for name, value in checks.items()}
        result.update({"completed": True, "passed": all(checks.values()), "checks": checks,
                       "coordinates": [[name, list(index)] for name, index in coordinates],
                       "encoder_columns": encoder_columns, "head_columns": head_columns,
                       "parameter_count": len(coordinates), "loss": stock_loss,
                       "encoder_metrics": {arm: error_metrics(arrays[arm][encoder_columns], arrays["bptt"][encoder_columns]) for arm in forward["gradients"]},
                       "head_metrics": error_metrics(arrays["exact"][head_columns], arrays["bptt"][head_columns]),
                       "finite_difference_metrics": [error_metrics(row, arrays["bptt"]) for row in finite],
                       "logical_bytes": {"bptt_cache_slots_including_aliases": cached_bytes,
                                         "one_dense_sensitivity": forward["terminal_exact"].nbytes,
                                         "one_compressed_diag": spec["batch"] * len(encoder_columns) * 8 if spec["kind"] == "diag_ssm" else None},
                       "wall_s_with_diagnostic_overhead": {"bptt": stock_wall, "forward_arms": forward_wall, "finite_difference": finite_wall}})
    except Exception as error:
        result["error"] = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
    finally:
        if meter:
            result.update({"actual_calls": meter.calls, "domain": meter.domain})
            result["observed_optimizer_steps"] = model.steps
            if fd_forward_before is not None:
                result["completed_fd_forward_calls"] = meter.calls["forward"]["completed"] - fd_forward_before
                result["completed_fd_coordinates"] = int(np.isfinite(arrays["finite_difference"]).sum())
            result["domain_margins"] = {name: plan["domain"][bound] - meter.domain[name] for name, bound in (
                ("sigmoid_max_abs", "sigmoid_abs_envelope"), ("tanh_max_abs", "tanh_abs_envelope"), ("logit_span", "logit_span_envelope"))}
        write_arrays(directory / "gradients.npz", arrays)
        write_arrays(directory / "trace-prefix.npz", trace)
        write_json(directory / "result.json", result)
    return result, arrays


def main():
    plan = json.loads((ROOT / "PLAN.json").read_text())
    manifest = json.loads((ROOT / "PRE_EXECUTION_SOURCE_MANIFEST.json").read_text())
    for name, expected in manifest["files"].items():
        assert digest((ROOT / name).read_bytes()) == expected["sha256"], name
    output = ROOT / "results"
    output.mkdir(exist_ok=False)
    environment = {"python": sys.version, "numpy": np.__version__, "platform": platform.platform()}
    write_json(output / "environment.json", environment)
    totals, results, scalar = {}, [], {}
    started = time.perf_counter()
    for spec in plan["cases"]:
        print(json.dumps({"event": "case_attempted", "id": spec["id"]}), flush=True)
        result, arrays = run_case(spec, plan, output, totals)
        results.append(result)
        if spec["mode"] == "analytic_scalar" and result["completed"]:
            scalar[spec["target"]] = {"gradient": arrays["bptt"][result["encoder_columns"]],
                                      "bindings": [result[key] for key in ("parameter_digest", "label_free_input_digest", "eligibility_digest")]}
        print(json.dumps({"event": "case_finished", "id": spec["id"], "completed": result["completed"], "passed": result["passed"]}), flush=True)
    geometry = {"completed": len(scalar) == 2, "passed": False}
    if geometry["completed"]:
        matrix = np.stack([scalar[0]["gradient"], scalar[1]["gradient"]], axis=1)
        singular = np.linalg.svd(matrix, compute_uv=False)
        gram = matrix.T @ matrix
        residual = np.linalg.norm(singular[1:]) / np.linalg.norm(singular)
        same_bindings = scalar[0]["bindings"] == scalar[1]["bindings"]
        geometry.update({"gram": gram.tolist(), "singular_values": singular.tolist(),
                         "identical_parameters_inputs_eligibility": same_bindings,
                         "rank": int(np.linalg.matrix_rank(matrix)), "best_rank_one_relative_residual": float(residual),
                         "passed": bool(same_bindings and np.allclose(gram, [[0.5625, 0], [0, 0.5625]], atol=5e-12, rtol=0)
                                        and np.allclose(singular, [0.75, 0.75], atol=5e-12, rtol=0)
                                        and abs(residual - 1 / np.sqrt(2)) < 5e-12)})
        write_arrays(output / "scalar-geometry.npz", {"gradient_matrix": matrix, "gram": gram, "singular_values": singular})
    budget_checks = {
        "parameter_coordinates": sum(result.get("parameter_count", 0) for result in results) == plan["budget"]["expected_parameter_coordinates_total"],
        "finite_difference_forward_calls": sum(result.get("completed_fd_forward_calls", 0) for result in results) == plan["budget"]["expected_finite_difference_forward_calls"],
        "optimizer_not_invoked": totals.get("fit_step", 0) == 0,
    }
    optimizer_steps = sum(result["observed_optimizer_steps"] for result in results) if all("observed_optimizer_steps" in result for result in results) else None
    passed = all(result["passed"] for result in results) and geometry["passed"] and all(budget_checks.values())
    completions = {name: sum(result.get("actual_calls", {}).get(name, {}).get("completed", 0) for result in results) for name in totals}
    report = {"source_commit": plan["source_commit"], "plan_sha256": digest((ROOT / "PLAN.json").read_bytes()),
              "attempted": len(results), "completed": sum(result["completed"] for result in results),
              "passed_cases": sum(result["passed"] for result in results), "all_checks_passed": passed,
              "operator_attempts": totals, "operator_completions": completions,
              "optimizer_steps": optimizer_steps, "budget_checks": budget_checks,
              "geometry": geometry, "cases": results,
              "wall_s": time.perf_counter() - started, "maxrss_native_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "environment": environment, "scope": "fixed-parameter derivative checks; no learning advantage or registry qualification"}
    write_json(output / "report.json", report)
    files = {str(path.relative_to(output)): {"bytes": path.stat().st_size, "sha256": digest(path.read_bytes())}
             for path in sorted(output.rglob("*")) if path.is_file()}
    write_json(output / "ARTIFACT_MANIFEST.json", files)
    print(json.dumps({key: report[key] for key in ("attempted", "completed", "passed_cases", "all_checks_passed", "operator_attempts", "operator_completions", "wall_s")}), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
