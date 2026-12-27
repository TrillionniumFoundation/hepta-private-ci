"""Predeclared analytic-Gaussian reference; no models or random samples."""
import argparse
import json
import math
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from positive_kernel import Parameters, evaluate, symmetric_grid

FORMULA_CALLS = {"expected_u": 0, "bump_base": 0, "expected_bump": 0}


def u(x):
    return .5 + .25 * math.sin(x) + .125 * math.cos(2*x)


def ux(x):
    return .25 * math.cos(x) - .25 * math.sin(2*x)


def uxx(x):
    return -.25 * math.sin(x) - .5 * math.cos(2*x)


def expected_u(m, v):
    FORMULA_CALLS["expected_u"] += 1
    return .5 + .25 * math.exp(-v/2) * math.sin(m) + .125 * math.exp(-2*v) * math.cos(2*m)


def bump_base(m, v):
    FORMULA_CALLS["bump_base"] += 1
    return .5 + .375 * math.exp(-v/2) * math.sin(m)


def expected_bump(m, v):
    FORMULA_CALLS["expected_bump"] += 1
    return .125 / math.sqrt(1+v) * math.exp(-(m-6)**2 / (2*(1+v)))


def write(path, value):
    with path.open("x") as stream:
        stream.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    protocol = json.loads(Path(args.protocol).read_text())
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=False)
    tol = protocol["float_observation_tolerance"]
    checks, rows = [], []
    kernels = entries = operators = 0
    def check(name, condition):
        checks.append({"name": name, "passed": bool(condition)})
        if not condition:
            write(out / "CHECKS.partial.json", checks)
            raise AssertionError(name)
    def admit(tag, r, p, inputs):
        nonlocal kernels, entries, operators
        write(out / f"OPERATOR_{operators+1:03d}.original.json",
              {"ordinal": operators+1, "tag": tag, "parameters": p.__dict__,
               "inputs": inputs, "return": r})
        operators += 1
        kernels += r["gaussian_expectation_evaluations"]
        entries += r["payoff_entries"]
        check(tag+":smoothing", abs(r["soft_minus_hard_score"]) <= p.h**2/100 + tol)
        check(tag+":roots", max(abs(r["hard_root_residual"]), abs(r["soft_root_residual"])) <= tol)
        check(tag+":positive_gradient", min(r["gradient_score"]) >= 0 and min(r["gradient_output"]) >= 0)
        check(tag+":gradient_sum", abs(r["gradient_score_sum"]-1) <= tol
              and abs(r["gradient_output_sum"]-1/r["soft_root_slope"]) <= tol)
        check(tag+":nonexpansion", r["gradient_output_sum"] <= 1/(1+p.rho*p.h)+tol)

    for h in protocol["h_values"]:
        na = int(math.ceil(2/h))+1
        if na % 2 == 0:
            na += 1
        aa, bb = symmetric_grid(.5, na), symmetric_grid(.16, 17)
        for sigma in protocol["sigma_values"]:
            for x in protocol["x_values"]:
                p = Parameters(h, sigma, .2, .05, .03, .01)
                r = evaluate(expected_u, x, aa, bb, p)
                tag = f"C01:h={h}:sigma={sigma}:x={x}"
                admit(tag, r, p, {"x": x, "a_grid": aa, "b_grid": bb,
                                 "expectation_profile": "trigonometric_u"})
                generator = .5*sigma*sigma*uxx(x)-.2*math.tanh(sigma*ux(x))**2-.05*u(x)-.03*u(x)**3-.01
                eh = (r["hard_output"]-u(x))/h-generator
                es = (r["soft_output"]-u(x))/h-generator
                row = {"x": x, "sigma": sigma, "h": h, "u": u(x), "generator": generator,
                       "hard_generator_residual": eh, "soft_generator_residual": es, "operator": r}
                write(out / f"CONSISTENCY_{len(rows)+1:03d}.original.json", row)
                rows.append(row)
                check(tag+":hard_consistency", abs(eh) <= protocol["hard_generator_bound_constant"]*h+tol)
                check(tag+":soft_consistency", abs(es) <= protocol["soft_generator_bound_constant"]*h+tol)
    write(out/"CONSISTENCY_ALL_75.json", rows)

    p = Parameters(1., 1., 1., 0., 0., 0.)
    aa, bb = symmetric_grid(.5, 257), symmetric_grid(.8, 129)
    lower = evaluate(bump_base, 0., aa, bb, p)
    admit("M01:lower", lower, p, {"x": 0., "a_grid": aa, "b_grid": bb,
                                "expectation_profile": "bump_base"})
    upper = evaluate(lambda m,v: bump_base(m,v)+expected_bump(m,v), 0., aa, bb, p)
    admit("M01:upper", upper, p, {"x": 0., "a_grid": aa, "b_grid": bb,
                                "expectation_profile": "bump_base_plus_positive_bump"})
    delta = expected_bump(0., 1.)
    z0 = .375*math.exp(-.5)
    old0 = .5-math.tanh(z0)**2
    old1 = .5+delta-math.tanh(z0+3*delta)**2
    lower_bound = expected_bump(-.8, 1.)
    hard_gain = upper["hard_output"]-lower["hard_output"]
    soft_gain = upper["soft_output"]-lower["soft_output"]
    monotonicity = {"old_direct_gain": old1-old0, "new_hard_gain": hard_gain, "new_soft_gain": soft_gain,
                    "common_positive_kernel_increment_lower_bound": lower_bound, "delta": delta,
                    "old_lower": old0, "old_upper": old1, "lower_operator": lower, "upper_operator": upper,
                    "old_and_new_are_different_finite_step_operators": True}
    write(out/"MONOTONICITY_COUNTEREXAMPLE.json", monotonicity)
    check("M01:old_negative", old1-old0 < 0)
    check("M01:hard_positive", hard_gain+tol >= lower_bound)
    check("M01:soft_positive", soft_gain+tol >= lower_bound)

    aa, bb = symmetric_grid(.5, 33), symmetric_grid(.16, 17)
    rotations = []
    for sigma in (1., -1.):
        p = Parameters(1/16, sigma, .2, .05, .03, .01)
        r = evaluate(expected_u, .7, aa, bb, p)
        admit("R01:sigma="+str(sigma), r, p, {"x": .7, "a_grid": aa, "b_grid": bb,
                                           "expectation_profile": "trigonometric_u"})
        rotations.append(r)
    rh = rotations[0]["hard_output"]-rotations[1]["hard_output"]
    rs = rotations[0]["soft_output"]-rotations[1]["soft_output"]
    write(out/"SCALAR_FACTOR_SIGN.json", {"positive_factor": rotations[0], "negative_factor": rotations[1],
          "hard_difference": rh, "soft_difference": rs, "scope": "scalar factor sign and symmetric grids only"})
    check("R01:hard_sign_invariance", abs(rh) <= tol)
    check("R01:soft_sign_invariance", abs(rs) <= tol)
    check("fixed_matrix", len(rows)==75)
    check("fixed_operators", operators==protocol["expected_operator_calls"])
    check("fixed_kernels", kernels==protocol["expected_expectation_evaluations"])
    check("fixed_payoffs", entries==protocol["expected_payoff_entries"])
    write(out/"FORMULA_CALL_COUNTS.json", FORMULA_CALLS)
    check("fixed_formula_helpers", FORMULA_CALLS==protocol["expected_formula_helper_calls"])
    by_h = []
    for h in protocol["h_values"]:
        group = [r for r in rows if r["h"]==h]
        by_h.append({"h":h, "max_hard_generator_error":max(abs(r["hard_generator_residual"]) for r in group),
                     "max_soft_generator_error":max(abs(r["soft_generator_residual"]) for r in group),
                     "hard_bound":.6*h, "soft_bound":.61*h})
    result = {"schema":"ndu.isaacs-positive-kernel.actual-reference.v1", "passed":True,
              "groups":["C01","M01","R01"], "consistency_matrix_entries":len(rows), "operator_calls":operators,
              "operator_expectation_callback_calls":kernels,
              "analytic_formula_helper_calls":FORMULA_CALLS,
              "analytic_formula_helper_calls_total":sum(FORMULA_CALLS.values()),
              "auxiliary_bump_bound_formula_calls":2, "payoff_entries":entries,
              "internal_checks":len(checks), "summary_by_h":by_h, "old_direct_gain":old1-old0,
              "new_hard_gain":hard_gain, "new_soft_gain":soft_gain,
              "numeric_arithmetic":"ordinary Python binary64; no directed intervals",
              "sampling_models_encoder_targets_remote_native_calls":0,
              "finite_step_original_operator_equivalence":False, "production_operator_modified":False,
              "shared_network_or_full_multimodal_optimality_claim":False}
    write(out/"CHECKS.json",checks)
    write(out/"RESULT.json",result)
    print(json.dumps({"passed":True,"groups":3,"consistency_entries":75,"operator_calls":operators},sort_keys=True))


if __name__ == "__main__":
    main()
