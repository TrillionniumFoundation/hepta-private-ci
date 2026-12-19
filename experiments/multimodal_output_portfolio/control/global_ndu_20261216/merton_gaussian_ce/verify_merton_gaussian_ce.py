#!/usr/bin/env python3
"""Fixed finite-law Merton/entropic-CE witness: no sampling or training."""
import argparse
from decimal import Decimal as D, getcontext
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import time
import traceback

getcontext().prec = 80
MU_EXACT, ETA = F(3, 5), D(1)
TOL, BISECTION_STEPS = D("1e-70"), 256
ACTIONS = (F(0), F(1, 4), F(3, 5), F(3, 4), F(1))
LAWS = {
    "A": (1, ((-1, F(1, 2)), (1, F(1, 2)))),
    "B": (3, ((-1, F(1, 6)), (0, F(2, 3)), (1, F(1, 6))))}


def dec(value):
    return D(value.numerator)/D(value.denominator) if isinstance(value, F) else D(value)


MU = dec(MU_EXACT)


def need(condition, message):
    if not condition:
        raise AssertionError(message)


def hyperbolic(x):
    positive, negative = x.exp(), (-x).exp()
    return (positive+negative)/2, (positive-negative)/2


def finite_expectation(name, alpha):
    square, atoms = LAWS[name]
    root = D(square).sqrt()
    weighted = [(dec(p)*(-ETA*alpha*D(sign)*root).exp(), D(sign)*root) for sign, p in atoms]
    partition = sum(weight for weight, _ in weighted)
    tilted_mean = sum(weight*x for weight, x in weighted)/partition
    tilted_variance = sum(weight*(x-tilted_mean)**2 for weight, x in weighted)/partition
    return {"partition": partition, "ce": MU*alpha-partition.ln()/ETA,
            "gradient": MU+tilted_mean, "hessian": -ETA*tilted_variance}


def analytic_expectation(name, alpha):
    if name == "A":
        cosh, sinh = hyperbolic(alpha)
        partition, penalty_gradient = cosh, sinh/cosh
    else:
        root = D(3).sqrt()
        cosh, sinh = hyperbolic(root*alpha)
        partition, penalty_gradient = (2+cosh)/3, root*sinh/(2+cosh)
    return {"partition": partition, "ce": MU*alpha-partition.ln(),
            "gradient": MU-penalty_gradient}


def moment_identity(name):
    square, atoms = LAWS[name]
    probability = sum((p for _, p in atoms), F(0))
    first_coefficient = sum((p*sign for sign, p in atoms), F(0))
    second = sum((p*sign**2*square for sign, p in atoms), F(0))
    fourth = sum((p*sign**4*square**2 for sign, p in atoms), F(0))
    need(probability == 1 and first_coefficient == 0 and second == 1, "exact moment matching")
    return {"probability_sum_exact": str(probability), "mean_sqrt_coefficient_exact": str(first_coefficient),
            "mean_exact": "0", "variance_exact": str(second), "fourth_moment_exact": str(fourth)}


def closed_optimum(name):
    if name == "A":
        return D(2).ln()
    root = D(3).sqrt()
    return ((2*root+D(34).sqrt())/(5-root)).ln()/root


def evaluate(name):
    closed = closed_optimum(name)
    need(D(0) < closed < D(1), "closed optimum in feasible interval")
    left, right = D(0), D(1)
    need(finite_expectation(name, left)["gradient"] > 0, "positive left derivative")
    need(finite_expectation(name, right)["gradient"] < 0, "negative right derivative")
    for _ in range(BISECTION_STEPS):
        middle = (left+right)/2
        if finite_expectation(name, middle)["gradient"] > 0:
            left = middle
        else:
            right = middle
    midpoint = (left+right)/2
    need(left-TOL <= closed <= right+TOL and right-left < TOL, "bisection versus closed root")
    rows, errors = [], []
    for label, alpha in [(str(a), dec(a)) for a in ACTIONS]+[("closed_optimum", closed)]:
        observed, reference = finite_expectation(name, alpha), analytic_expectation(name, alpha)
        local_errors = {key: abs(observed[key]-reference[key]) for key in reference}
        errors.extend(local_errors.values())
        need(max(local_errors.values()) < TOL, "finite expectation versus hyperbolic expression")
        need(observed["hessian"] < 0, "strictly negative tilted variance witness")
        rows.append({"action": label, "alpha": str(alpha), "finite_expectation_decimal": {
            key: str(value) for key, value in observed.items()},
            "analytic_reference_errors": {key: str(value) for key, value in local_errors.items()}})
    optimal = finite_expectation(name, closed)
    gaussian_choice = finite_expectation(name, MU)
    regret = optimal["ce"]-gaussian_choice["ce"]
    need(abs(optimal["gradient"]) < TOL and gaussian_choice["gradient"] > 0 and regret > 0,
         "true optimum improves Gaussian recommendation")
    return {"status": "passed", "law": name, "moment_identity": moment_identity(name),
        "closed_optimum": str(closed), "bisection": {"steps": BISECTION_STEPS, "left": str(left), "right": str(right),
            "width": str(right-left), "midpoint_error": str(abs(midpoint-closed)),
            "left_gradient": str(finite_expectation(name, left)["gradient"]),
            "right_gradient": str(finite_expectation(name, right)["gradient"])},
        "true_optimal_ce": str(optimal["ce"]), "gaussian_recommendation": str(MU),
        "true_ce_at_gaussian_recommendation": str(gaussian_choice["ce"]),
        "true_gradient_at_gaussian_recommendation": str(gaussian_choice["gradient"]),
        "true_regret_of_gaussian_recommendation": str(regret),
        "max_formula_crosscheck_error": str(max(errors)), "action_checks": rows}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started, cases, failure = time.perf_counter(), [], None
    try:
        cases = [evaluate(name) for name in LAWS]
        need(cases[0]["closed_optimum"] != cases[1]["closed_optimum"], "matched moments do not determine optimum")
        need(abs(D(cases[0]["true_optimal_ce"])-(MU*D(2).ln()-(D(5)/4).ln())) < TOL,
             "law A closed objective identity")
    except Exception:
        failure = traceback.format_exc()
    report = {"schema": "hepta-merton-gaussian-ce-finite-witness-v1",
        "status": "passed" if failure is None and len(cases) == 2 else "failed",
        "scope": "finite-law risk-control mechanism; no multimodal quality claim",
        "random_draws": 0, "training_updates": 0, "gpu_requested": False,
        "python": platform.python_version(), "decimal_precision": getcontext().prec,
        "cohort": {"mu_exact": str(MU_EXACT), "eta": str(ETA), "feasible_interval": ["0", "1"],
            "fixed_action_checks_exact": list(map(str, ACTIONS)), "bisection_steps": BISECTION_STEPS,
            "tolerance": str(TOL), "laws": {name: {"support_form": "sign*sqrt(radicand)",
                "radicand": square, "atoms": [{"sign": sign, "probability_exact": str(p)} for sign, p in atoms]}
                for name, (square, atoms) in LAWS.items()}},
        "gaussian_profile": {"mean_exact": "0", "variance_exact": "1", "cost": "0",
            "ce_formula": "0.6*alpha-alpha**2/2", "optimal_alpha_exact": str(MU_EXACT),
            "optimal_ce_exact": str(MU_EXACT**2/2)},
        "cases": cases, "failure": failure, "wall_seconds": time.perf_counter()-started,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "limitations": ["Finite expectations use 80-digit Decimal exp/log/sqrt, not outward-rounded intervals.",
                        "Global optimality follows from analytic strict concavity, not the finite action checks.",
                        "No Gaussian-law empirical fit, neural model training, or dynamic NDU optimality is claimed."]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "cases": len(cases), "wall_seconds": report["wall_seconds"],
        "summary": [{"law": c["law"], "optimal_alpha": c["closed_optimum"],
                     "regret_at_point_six": c["true_regret_of_gaussian_recommendation"]} for c in cases]}))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())

