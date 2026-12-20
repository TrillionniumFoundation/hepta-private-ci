"""Frozen fixed-feature boundary examples; imports only the existing quadratic solver."""
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def scalar_oracle(k):
    # The proof of monotonicity and the unique root is in the accompanying note.
    # Decimal exp is high precision but does not make this an outward interval.
    with localcontext() as context:
        context.prec = 90
        low, high = Decimal(5)/12, Decimal(1)/2
        a, lam, scale = Decimal(5)/8, Decimal(1)/8, Decimal(8)
        def residual(t):
            p1 = 1/(1+(a*k*(2*t-1)/scale).exp())
            return (a+lam)*t-a*p1
        assert residual(low) < 0 < residual(high)
        for _ in range(240):
            middle = (low+high)/2
            if residual(middle) < 0:
                low = middle
            else:
                high = middle
        root = (low+high)/2
        p1 = 1/(1+(a*k*(2*root-1)/scale).exp())
        loss0, loss1 = a*k*root**2/scale, a*k*(root-1)**2/scale
        risk = ((loss0.exp()+loss1.exp())/2).ln()
        return {"active_generated_coordinates": k, "coefficient": str(root),
                "alpha_second_sample": str(p1), "risk_without_ridge": str(risk),
                "regularized_primal": str(risk+lam*k*root**2/scale),
                "decimal_bisection_endpoints": [str(low), str(high)],
                "precision": 90, "bisections": 240, "outward_interval": False}


def main():
    started = time.perf_counter()
    plan_path = HERE/"boundary_training_plan.json"
    plan = json.loads(plan_path.read_text())
    solver_path = HERE.parent/"convex_readout/solver.py"
    assert sha(solver_path.read_bytes()) == plan["solver_sha256"]
    spec = importlib.util.spec_from_file_location("frozen_boundary_quadratic_solver", solver_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    features = np.array(plan["features"], dtype=np.float64)
    fixtures = {
        "direct_full": plan["original_direct_target_rows"],
        "direct_boundary": plan["boundary_direct_target_rows"],
        "residual_full": plan["original_residual_target_rows"],
        "residual_boundary": plan["boundary_residual_target_rows"],
    }
    lam = Fraction(*plan["regularization"])
    scale = Fraction(plan["original_full_output_scale"])
    # F_MSE(u,v)=(3u^2-2u+1+3v^2-2v+1)/64.
    # The two coordinates have independent copies of one exact quadratic.
    minimum = Fraction(1, 3)
    def coordinate_objective(w):
        return (w*w+(w-1)**2)/(8*scale)+lam*w*w/scale
    exact_checks = []
    for w in (Fraction(-2, 3), Fraction(0), minimum, Fraction(1, 2), Fraction(7, 5)):
        value = coordinate_objective(w)
        completed_square = Fraction(3, 64)*(w-minimum)**2+Fraction(1, 96)
        assert value == completed_square
        exact_checks.append({"coefficient": pair(w), "objective": pair(value),
                             "completed_square": pair(completed_square)})
    oracles = {str(k): scalar_oracle(k) for k in (1, 2)}
    fits = {}
    for fixture, target in fixtures.items():
        for objective in ("mse", "ndu"):
            blocks = [module.Block(mode,
                        np.array(target, dtype=np.float64) if mode == 1 else np.zeros((2, 1)),
                        np.ones(2), float(scale)) for mode in range(4)]
            problem = module.QuadraticReadout(features, blocks, regularization=float(lam), rho=plan["rho"])
            fitted = problem.fit(objective, tolerance=plan["tolerance"], max_iterations=plan["max_iterations"])
            prediction = problem.predict_blocks(fitted, features)[1]
            assert np.max(np.abs(prediction[0]-prediction[1])) == 0
            record = {"fixture": fixture, "objective": objective,
                      "coefficients": prediction[0].tolist(), "missing_coefficient": float(prediction[0, -1]),
                      "alpha": fitted["alpha"].tolist(), "c": fitted["c"].tolist(),
                      "losses": fitted["losses"].tolist(), "primal": fitted["primal"],
                      "dual": fitted["dual"], "gap": fitted["gap"], "penalty": fitted["penalty"],
                      "metadata": fitted["metadata"]}
            if objective == "mse":
                record["absolute_missing_error_vs_exact_rational"] = abs(record["missing_coefficient"]-float(minimum))
            else:
                k = 2 if fixture == "direct_full" else 1
                record["absolute_missing_error_vs_decimal_scalar_root"] = abs(record["missing_coefficient"]-float(oracles[str(k)]["coefficient"]))
            fits[fixture+"__"+objective] = record
    def coefficient(fixture, objective):
        return fits[fixture+"__"+objective]["missing_coefficient"]
    comparisons = {
        "mse_direct_missing_difference": coefficient("direct_full", "mse")-coefficient("direct_boundary", "mse"),
        "mse_residual_missing_difference": coefficient("residual_full", "mse")-coefficient("residual_boundary", "mse"),
        "ndu_direct_missing_difference": coefficient("direct_full", "ndu")-coefficient("direct_boundary", "ndu"),
        "ndu_residual_missing_difference": coefficient("residual_full", "ndu")-coefficient("residual_boundary", "ndu"),
        "residual_known_coefficients": {objective: fits["residual_full__"+objective]["coefficients"][0]
                                        for objective in ("mse", "ndu")},
    }
    passed = (all(f["absolute_missing_error_vs_exact_rational"] < 1e-13 for f in fits.values() if f["objective"] == "mse")
              and all(f["gap"] <= plan["tolerance"] and f["absolute_missing_error_vs_decimal_scalar_root"] < 1e-5
                      for f in fits.values() if f["objective"] == "ndu")
              and abs(comparisons["ndu_residual_missing_difference"]) < 1e-13
              and comparisons["ndu_direct_missing_difference"] > 1e-3
              and all(v == 0 for v in comparisons["residual_known_coefficients"].values()))
    result = {"schema": "hepta.ndu.boundary-training-synthetic-results.v1", "passed": passed,
              "plan_sha256": sha(plan_path.read_bytes()), "source_sha256": sha(Path(__file__).read_bytes()),
              "solver_sha256": plan["solver_sha256"], "numpy_version": np.__version__,
              "scientific_bank_models_or_outputs_opened": False, "new_remote_compute": False,
              "neural_global_optimum_claimed": False, "outward_numeric_gap_claimed": False,
              "exact_mse_missing_minimizer": pair(minimum), "exact_mse_full_minimum": ["1", "48"],
              "exact_mse_boundary_minimum": ["1", "96"], "exact_mse_checks": exact_checks,
              "independent_scalar_oracles": oracles, "fits": fits, "comparisons": comparisons,
              "wall_seconds": time.perf_counter()-started}
    (HERE/"boundary_training_results.json").write_text(json.dumps(result, sort_keys=True, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"passed": passed, "comparisons": comparisons,
                      "ndu_roots": {k: v["coefficient"] for k,v in oracles.items()},
                      "wall_seconds": result["wall_seconds"]}, sort_keys=True))
    if not passed:
        raise SystemExit("synthetic comparison did not meet its declared checks")


if __name__ == "__main__":
    main()
