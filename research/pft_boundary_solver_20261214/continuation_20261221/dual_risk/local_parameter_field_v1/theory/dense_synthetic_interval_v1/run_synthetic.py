"""One predeclared synthetic suite; no model, corpus or retained teacher input."""
import argparse
import hashlib
import json
import math
import time
from fractions import Fraction
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

from dense_prox import Problem
import interval_math as exact

CASES = [
    {"name": "binary_analytic", "z": [[0.0, 0.0]], "q": [1.75],
     "w": [0, 1], "y": [0], "alpha": "1/5"},
    {"name": "heterogeneous_complete", "z": [[0.0, -1.0, 1.3, 0.5],
       [1.0, -0.7, 0.0, 0.2]], "q": [0.75, 2.5],
     "w": [0, 1, 2, 3], "y": [0, 2], "alpha": "1/5"},
    {"name": "fixed_frozen_columns", "z": [[0.3, 1.1, -0.5, 0.0, -1.0],
       [-0.2, 0.9, 0.6, -0.4, 0.1]], "q": [1.0, 3.0],
     "w": [0, 2, 4], "y": [2, 4], "alpha": "3/20"},
]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def serial(value):
    if isinstance(value, Fraction):
        return exact.fraction_record(value)
    if isinstance(value, dict):
        return {key: serial(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [serial(item) for item in value]
    if isinstance(value, np.ndarray):
        return value.tolist()
    return value


def independent_slsqp(case, start):
    z, q = np.array(case["z"]), np.array(case["q"])
    w, y = np.array(case["w"]), np.array(case["y"])
    shape = len(q), len(w)
    alpha = float(Fraction(case["alpha"]))

    def objective(x):
        a = x.reshape(shape)
        return float(np.sum(a * a / (2 * q[:, None])))

    def gradient(x):
        return (x.reshape(shape) / q[:, None]).ravel()

    def complete_loss(x):
        a = z.copy()
        a[:, w] += x.reshape(shape)
        m = a.max(axis=1)
        e = np.exp(a - m[:, None])
        p = e / e.sum(axis=1)[:, None]
        losses = m + np.log(e.sum(axis=1)) - a[np.arange(len(y)), y]
        g = p[:, w]
        for row, label in enumerate(y):
            g[row, np.flatnonzero(w == label)[0]] -= 1
        return float(losses.sum()), g.ravel()

    result = minimize(objective, np.asarray(start).ravel(), jac=gradient,
        constraints=[{"type": "ineq", "fun": lambda x: alpha - complete_loss(x)[0],
                      "jac": lambda x: -complete_loss(x)[1]}],
        method="SLSQP", options={"maxiter": 200, "ftol": 1e-12, "disp": False})
    return {"success": bool(result.success), "status": int(result.status),
            "message": str(result.message), "iterations": int(result.nit),
            "energy": float(result.fun), "loss": complete_loss(result.x)[0],
            "v": result.x.reshape(shape)}


def run_case(case):
    started = time.perf_counter()
    alpha = Fraction(case["alpha"])
    problem = Problem(case["z"], case["q"], case["w"], case["y"], alpha)
    proposed = problem.solve()
    checked = exact.finish(case["z"], case["q"], case["w"], case["y"],
        proposed["v"].tolist(), proposed["slater"].tolist(), proposed["lambda"], alpha)
    oracle = independent_slsqp(case, proposed["slater"])
    value = problem.evaluate(proposed["v"], proposed["lambda"])
    inverse_errors = []
    for i, p in enumerate(value["p"]):
        h = np.eye(len(p)) / problem.q[i] + proposed["lambda"] * (np.diag(p) - np.outer(p, p))
        wanted = np.linalg.solve(h, value["gradient"][i])
        obtained = problem.inverse_product(value["p"], value["p0"],
            proposed["lambda"], value["gradient"])[i]
        inverse_errors.append(float(np.max(np.abs(wanted - obtained))))
    coefficient_difference = float(np.max(np.abs(np.asarray(checked["saved"]) - oracle["v"])))
    gates = {
        "strict_rational_feasibility": checked["accepted"],
        "strict_rational_gap": Fraction(0) <= checked["gap"] <= Fraction(1, 100000),
        "independent_slsqp_success": oracle["success"],
        "oracle_energy_within_proved_bounds_up_to_numeric_error":
            float(checked["dual_lower"]) - 1e-8 <= oracle["energy"] <= float(checked["energy"]) + 1e-8,
        "oracle_coefficients": coefficient_difference <= 1e-4,
        "hessian_inverse_dense_reference": max(inverse_errors) <= 1e-10,
    }
    analytic = None
    if case["name"] == "binary_analytic":
        elo, ehi = exact.exp_bounds(alpha)
        alo = -exact.log_bounds(ehi - 1)[1] / 2
        ahi = -exact.log_bounds(elo - 1)[0] / 2
        q = exact.rational(case["q"][0])
        oracle_energy = alo * alo / q, ahi * ahi / q
        gates["analytic_energy_exact_order"] = (
            checked["dual_lower"] <= oracle_energy[0] <= oracle_energy[1] <= checked["energy"])
        gates["dense_below_scalar_exact_lower"] = checked["energy"] < 2 * oracle_energy[0]
        analytic = {"coefficient_interval": (alo, ahi), "energy_interval": oracle_energy,
                    "scalar_target_only_energy_interval": tuple(2 * e for e in oracle_energy)}
    return {"name": case["name"], "gates": gates, "all_passed": all(gates.values()),
            "proposal": proposed, "rigorous_saved_point": checked, "oracle": oracle,
            "analytic": analytic, "max_inverse_error": max(inverse_errors),
            "max_coefficient_difference": coefficient_difference,
            "wall_seconds": time.perf_counter() - started}


def arithmetic_check():
    elo, ehi = exact.exp_bounds(1)
    nlo, nhi = exact.exp_bounds(-1)
    llo, lhi = exact.log_bounds(2)
    slo, shi = exact.sqrt_bounds(2)
    gates = {
        "exponential_zero": exact.exp_bounds(0) == (Fraction(1), Fraction(1)),
        "logarithm_one": exact.log_bounds(1) == (Fraction(0), Fraction(0)),
        "exponential_bounds": Fraction(8, 3) < elo <= ehi < Fraction(11, 4),
        "reciprocal_product": elo * nlo <= 1 <= ehi * nhi,
        "logarithm_bounds": Fraction(2, 3) < llo <= lhi < Fraction(7, 10),
        "sqrt_squared": slo * slo <= 2 <= shi * shi,
    }
    return {"name": "exact_series", "gates": gates, "all_passed": all(gates.values()),
            "exp1": (elo, ehi), "log2": (llo, lhi), "sqrt2": (slo, shi)}


def residual_check():
    q, multiplier = Fraction(7, 4), Fraction(3, 2)
    low, high = Fraction(0), q * multiplier
    for _ in range(64):
        middle = (low + high) / 2
        elo, ehi = exact.exp_bounds(2 * middle)
        rlo = middle / q - multiplier / (1 + elo)
        rhi = middle / q - multiplier / (1 + ehi)
        if rlo > 0:
            high = middle
        elif rhi < 0:
            low = middle
        else:
            break
    midpoint = float((low + high) / 2)
    v = [[midpoint + 0.03, -midpoint]]
    result = exact.assess([[0, 0]], [q], [0, 1], [0], v, multiplier, Fraction(1, 5))
    loss_oracle = (
        exact.log_bounds(1 + exact.exp_bounds(-2 * high)[0])[0],
        exact.log_bounds(1 + exact.exp_bounds(-2 * low)[1])[1])
    pl = 1 / (1 + exact.exp_bounds(2 * high)[1])
    ph = 1 / (1 + exact.exp_bounds(2 * low)[0])
    slope_oracle = (
        2 * q * pl * pl / (1 + 2 * multiplier * q * ph * (1 - ph)),
        2 * q * ph * ph / (1 + 2 * multiplier * q * pl * (1 - pl)))
    deviations = [
        max(abs(exact.rational(v[0][0]) - low), abs(exact.rational(v[0][0]) - high)),
        max(abs(exact.rational(v[0][1]) + low), abs(exact.rational(v[0][1]) + high))]
    distance_upper = exact.sqrt_bounds(sum(x * x for x in deviations))[1]
    arbitrary_boundary = sum(result["prox_loss"]) / 2
    ambiguous = exact.assess([[0, 0]], [q], [0, 1], [0], v, multiplier, arbitrary_boundary)
    gates = {
        "distance_to_independent_root": distance_upper <= result["cells"][0]["distance_upper"],
        "prox_loss_interval": result["prox_loss"][0] <= loss_oracle[0] <=
                             loss_oracle[1] <= result["prox_loss"][1],
        "derivative_interval": result["negative_derivative"][0] <= slope_oracle[0] <=
                              slope_oracle[1] <= result["negative_derivative"][1],
        "ambiguous_sign_retained": ambiguous["prox_classification"] == "unresolved",
    }
    return {"name": "residual_and_slope_enclosure", "gates": gates,
            "all_passed": all(gates.values()), "root_interval": (low, high),
            "oracle_loss": loss_oracle, "oracle_negative_derivative": slope_oracle,
            "distance_upper": distance_upper, "assessment": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    manifest_path = root / "SOURCE_MANIFEST.json"
    if digest(manifest_path) != args.manifest_sha256:
        raise ValueError("frozen manifest mismatch")
    manifest = json.loads(manifest_path.read_text())
    expected = {key: row["sha256"] for key, row in manifest["files"].items()}
    before = {key: digest(root / key) for key in expected}
    if before != expected:
        raise ValueError("frozen source mismatch")
    wall, cpu = time.perf_counter(), time.process_time()
    tests = []
    for name, operation in [("exact_series", arithmetic_check),
                            ("residual_enclosure", residual_check)] + [
            (case["name"], lambda case=case: run_case(case)) for case in CASES]:
        try:
            tests.append(operation())
        except Exception as error:
            tests.append({"name": name, "all_passed": False,
                          "error_type": type(error).__name__, "error": str(error)})
    after = {key: digest(root / key) for key in expected}
    result = {"schema": "dense_synthetic_interval_v1", "complete": True,
              "all_passed": all(row["all_passed"] for row in tests) and before == after,
              "source_manifest_sha256": args.manifest_sha256,
              "source_before": before, "source_after": after,
              "tests": tests, "real_teacher_inputs_read": 0,
              "new_model_calls": 0, "new_corpus_reads": 0, "real_dense_fits": 0,
              "iid_arrays_read": 0, "newton_synthetic_problems": len(CASES),
              "independent_slsqp_synthetic_problems": len(CASES),
              "wall_seconds": time.perf_counter() - wall,
              "cpu_seconds": time.process_time() - cpu}
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(serial(result), stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"complete": True, "all_passed": result["all_passed"],
                      "tests": len(tests), "result_sha256": digest(output)}))
    return 0 if result["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
