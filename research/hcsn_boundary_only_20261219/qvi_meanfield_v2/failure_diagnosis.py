"""Read the failed v1 node and perform retained local causal diagnostics only."""

import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import time

import numpy as np
import scipy
from scipy.optimize import root


def convert(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {key: convert(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [convert(item) for item in value]
    return value


def run(raw, destination):
    started = time.perf_counter()
    raw, destination = Path(raw), Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(__file__, destination / "diagnosis_source.py")
    freeze = json.loads((raw / "freeze.json").read_text())
    identities = {str(path.relative_to(raw)): hashlib.sha256(path.read_bytes()).hexdigest()
                  for path in sorted(raw.rglob("*")) if path.is_file()}
    for relative, expected in freeze["published_source_manifest"]["files"].items():
        if identities["source_snapshot/" + relative] != expected:
            raise ValueError("frozen source changed: " + relative)
    sys.dont_write_bytecode = True
    model_path = raw / "source_snapshot/research/hcsn_boundary_only_20261219/qvi_meanfield_v1/meanfield.py"
    spec = importlib.util.spec_from_file_location("_v1_failed_node", model_path)
    model = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(model)
    case = next(c for c in freeze["protocol"]["cases"] if c["name"] == "mixed_drift_pair")
    failure = json.loads((raw / "mixed_drift_pair/fixed_N64_failure.json").read_text())
    partial = failure["partial_trace"]
    node, count = partial["node"], len(case["physics"])
    intervals, order = 64, freeze["protocol"]["quadrature_order"]
    knots = np.linspace(0., case["horizon"], intervals + 1)[:node + 1]
    c0 = [model.layer().inverse_boundary(p, b)["center"] for p, b in zip(case["physics"], case["initial_boundaries"])]
    past_j, past_v = np.asarray(partial["flux"])[:, :node], np.asarray(partial["velocity"])[:, :node]
    initial = np.r_[past_j[:, -1], past_v[:, -1]]

    def evaluate(z):
        j = np.column_stack((past_j, z[:count]))
        v = np.column_stack((past_v, z[count:]))
        metrics = [model.history(knots[-1], knots, j[i], v[i], c0[i], case["initial_positions"][i], case["physics"][i], order)
                   for i in range(count)]
        residual = np.r_[z[:count] - [m["flux_rhs"] for m in metrics], z[count:]]
        jacobian = np.eye(2 * count)
        for i, m in enumerate(metrics):
            jacobian[i, i] -= m["flux_jacobian"][-1]
            jacobian[i, count + i] = -m["velocity_jacobian"][-1]
        return residual, jacobian, metrics

    f0, jac0, metrics0 = evaluate(initial)
    step = np.linalg.solve(jac0, -f0)
    newton_point = initial + step
    newton_residual, newton_jacobian, _ = evaluate(newton_point)
    saved_point = np.r_[np.asarray(partial["flux"])[:, -1], np.asarray(partial["velocity"])[:, -1]]
    saved_residual, saved_jacobian, _ = evaluate(saved_point)
    saved_error = float(np.max(np.abs(saved_residual - partial["records"][-1]["residual"])))
    if saved_error > 2e-13 or np.max(np.abs(newton_residual)) > 2e-10:
        raise AssertionError("saved-node or independent Newton reconstruction failed")
    attempts = []
    for name, start, affine in (("same_initial_full_node", initial, False),
                               ("zero_initial_same_full_node", np.zeros_like(initial), False),
                               ("same_initial_affine_node", initial, True)):
        calls, cache = [], [None, None]

        def cached(z):
            if cache[0] is None or not np.array_equal(z, cache[0]):
                value = (jac0 @ (z - newton_point), jac0, None) if affine else evaluate(z)
                cache[:] = [z.copy(), value]
            return cache[1]

        def fun(z):
            residual = cached(z)[0]
            calls.append({"kind": "function", "x": z.copy(), "residual": residual.copy()})
            return residual.copy()

        def jac(z):
            value = cached(z)[1]
            calls.append({"kind": "jacobian", "x": z.copy(), "jacobian": value.copy()})
            return value.copy()

        clock = time.perf_counter()
        answer = root(fun, start, jac=jac, method="hybr", options={"xtol": 1e-10})
        residual = cached(answer.x)[0]
        attempts.append({"name": name, "seconds": time.perf_counter() - clock,
                         "x0": start, "x": answer.x, "residual": residual,
                         "success": bool(answer.success), "status": int(answer.status), "message": answer.message,
                         "nfev": int(answer.nfev), "njev": int(answer.njev), "calls": calls})
    diag = np.linalg.norm(jac0, axis=0)
    diag[diag == 0] = 1.
    radius = 100 * np.linalg.norm(diag * initial)
    unchanged = {str(path.relative_to(raw)): hashlib.sha256(path.read_bytes()).hexdigest()
                 for path in sorted(raw.rglob("*")) if path.is_file()}
    report = {"schema": "hcsn.meanfield.v1-failure-node-diagnosis.v1", "development_only": True,
              "new_qualification_solve": False, "versions": {"python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__},
              "source_commit": freeze["published_source_manifest"]["source_commit"], "case": case,
              "node": node, "knots": knots, "old_partial_trace": partial, "initial_centers": c0,
              "initial_point": initial, "initial_residual": f0, "initial_jacobian": jac0, "initial_metrics": metrics0,
              "newton_step": step, "newton_point": newton_point, "newton_residual": newton_residual,
              "newton_jacobian": newton_jacobian, "saved_node_residual_reconstruction_error": saved_error,
              "saved_node_jacobian": saved_jacobian, "column_norm_scaling": diag,
              "minpack_initial_step_bound": radius, "scaled_newton_step_norm": np.linalg.norm(diag * step),
              "newton_step_to_initial_radius_ratio": np.linalg.norm(diag * step) / radius,
              "hybr_diagnostic_attempts": attempts, "input_identities": identities,
              "raw_files_unchanged": identities == unchanged, "diagnosis_seconds": time.perf_counter() - started,
              "primary_method_source": "https://netlib.org/minpack/hybrj.f",
              "scope": "Same frozen failed node plus one-step exact-Jacobian and initializer controls; no trajectory qualification rerun."}
    if identities != unchanged:
        raise AssertionError("raw input changed")
    (destination / "diagnosis.json").write_text(json.dumps(convert(report), indent=2, allow_nan=False) + "\n")
    return report


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: python failure_diagnosis.py IMMUTABLE_V1_RAW NEW_OUTPUT")
    result = run(sys.argv[1], sys.argv[2])
    print(json.dumps(convert({key: result[key] for key in ("node", "newton_residual", "minpack_initial_step_bound", "newton_step_to_initial_radius_ratio", "raw_files_unchanged", "diagnosis_seconds")})))
