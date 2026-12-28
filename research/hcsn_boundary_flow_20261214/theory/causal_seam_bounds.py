"""Exact C1 branch-mismatch bounds for the fixed clean four-state field.

This verifies an error budget for a future piecewise-polynomial path. It does
not construct that path, locate its seams, or prove a periodic orbit.
"""

from fractions import Fraction as F
import argparse
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TABLE_SHA = "917aa1e199f80caffe3a8039bcae8d7791b56b7eaead58e237951b1e9923fcd8"


def encode(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "display_only": float(value)}


def derive():
    raw = (ROOT/"reference/liquidity_field_table_v1.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != TABLE_SHA:
        raise ValueError("fixed table changed")
    table = json.loads(raw)
    matrix = [[F(value) for value in row] for row in table["chebyshev_coefficients"]]
    epsilon, seam_tolerance = F(1, 1024), F(1, 2**116)
    scale, half = F(table["state_scale"]), F(table["liquidity_half"])
    amplitude = F(.0004)
    u = epsilon/scale
    p_abs = sum((abs(row[k+2])*u**k for row in matrix for k in range(31)), F(0))
    q_abs = sum((abs(row[k+33])*u**k for row in matrix for k in range(31)), F(0))
    rho_abs = sum((abs(row[1]) for row in matrix), F(0))
    denominator = 1-p_abs*epsilon**2
    # exp(|x|)<=1/(1-epsilon), with the integral Taylor remainder /2.
    risk_coefficient = q_abs+rho_abs/(2*(1-epsilon))
    call_coefficient = F(.25)*p_abs*(F(.05)+epsilon)/denominator
    zero_coefficient = max(call_coefficient+F(1.62)*risk_coefficient,
                           F(.03)*F(1.62)*risk_coefficient/F(7, 100))
    lower_width = F(float(F(-.12)-F(-1.)))
    upper_width = F(float(F(.3)-F(.2)))
    lower_coefficient = 12/lower_width**2+8*epsilon/lower_width**3
    upper_coefficient = 12/upper_width**2+8*epsilon/upper_width**3
    common_coefficient = F(2048)
    seam_defect = common_coefficient*seam_tolerance**2
    polynomial_defect = F(1, 2**216)
    existing_defect_target = F(1, 2**213)
    final_root_residual = F(1, 2**170)
    final_root_output_error = F(8)/F(3, 200)*final_root_residual
    closure_half_budget = F(1, 2**147)
    checks = {
        "liquidity_chebyshev_range": 0 < amplitude < half,
        "disjoint_seam_neighborhoods": epsilon < F(.12)/2 and epsilon < F(.2)/2,
        "analytic_call_denominator_positive": denominator > 0,
        "zero_seam_coefficient": zero_coefficient < common_coefficient,
        "lower_confinement_seam_coefficient": lower_coefficient < common_coefficient,
        "upper_confinement_seam_coefficient": upper_coefficient < common_coefficient,
        "intermediate_seam_inside_derived_strip": seam_tolerance < epsilon,
        "seam_defect_power_identity": seam_defect == F(1, 2**221),
        "conditional_combined_defect_budget": polynomial_defect+seam_defect < existing_defect_target,
        "final_root_error_fits_closure_reserve": final_root_output_error < closure_half_budget/16,
    }
    values = {
        "strip_epsilon": epsilon, "P_abs_on_zero_strip": p_abs,
        "Q_abs_on_zero_strip": q_abs, "rho_abs": rho_abs,
        "positive_branch_denominator_lower": denominator,
        "risk_zero_seam_quadratic_coefficient": risk_coefficient,
        "call_zero_seam_quadratic_coefficient": call_coefficient,
        "zero_seam_weighted_coefficient": zero_coefficient,
        "lower_seam_weighted_coefficient": lower_coefficient,
        "upper_seam_weighted_coefficient": upper_coefficient,
        "uniform_weighted_quadratic_coefficient": common_coefficient,
        "intermediate_seam_margin_tolerance": seam_tolerance,
        "maximum_branch_mismatch_defect": seam_defect,
        "conditional_pure_branch_polynomial_defect_budget": polynomial_defect,
        "conditional_combined_defect": polynomial_defect+seam_defect,
        "existing_uniform_state_defect_target": existing_defect_target,
        "final_approximate_root_margin_residual": final_root_residual,
        "conditional_final_root_output_error": final_root_output_error,
    }
    return {
        "schema": "hcsn-fixed-clean-c1-seam-mismatch-bounds-v1",
        "proof_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "table_sha256": TABLE_SHA, "checks": checks, "static_checks_pass": all(checks.values()),
        "bounds": {name: encode(value) for name, value in values.items()},
        "norm": "(x,h,z,q=z-w/2), weights (1,7/100,2,1)",
        "scope": "At any of the three interior seams, switching between its two analytic continuations only where |x-seam|<=delta adds at most 2048 delta^2 to the weighted vector-field defect. This has to be verified for the entire actual approximate path, not just its knot values.",
        "polynomial_defect_computed": False, "seam_location_verified": False,
        "periodic_orbit_existence_proven": False,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("new result path required")
    result = derive()
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"static_checks_pass": result["static_checks_pass"],
                      "bounds_display_only": {name: value["display_only"] for name, value in result["bounds"].items()},
                      "periodic_orbit_existence_proven": False}, indent=2))
    if not result["static_checks_pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
