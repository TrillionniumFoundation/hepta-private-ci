"""Exact analytic-extension Jacobian mismatch check; no trajectories.

Separate from the already executed field-value seam bound. In particular,
the true-piece Hessian bound is not silently applied on the wrong side of
a seam. This file must retain a fresh output when eventually executed.
"""

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TABLE_SHA = "917aa1e199f80caffe3a8039bcae8d7791b56b7eaead58e237951b1e9923fcd8"


def encoded(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "display_only": float(value)}


def derive():
    path = ROOT/"reference/liquidity_field_table_v1.json"
    if hashlib.sha256(path.read_bytes()).hexdigest() != TABLE_SHA:
        raise ValueError("same frozen table required")
    table = json.loads(path.read_text())
    c = [[F(v) for v in row] for row in table["chebyshev_coefficients"]]
    strip = F(1, 1024)
    scale, half = F(table["state_scale"]), F(table["liquidity_half"])
    amplitude, rest, gain, adapt, h_weight, z_weight = map(F, (.0004, .05, 1.62, .03, .07, 2.))
    # The proof's norm uses exact7/100, not binary64 .07.
    h_weight = F(7, 100)
    u = strip/scale

    def poly_bound(offset, x_order=0, z_order=0):
        if x_order not in (0, 1) or z_order not in (0, 1):
            raise ValueError("first derivatives suffice here")
        answer = F(0)
        for j, row in enumerate(c):
            cheb = F(j*j)*amplitude/half if z_order else F(1)
            for k in range(x_order, 31):
                power = u**(k-x_order)
                derivative = F(k)/scale if x_order else F(1)
                answer += abs(row[offset+k])*cheb*derivative*power
        return answer

    P, Px, Pz = poly_bound(2), poly_bound(2, 1), poly_bound(2, z_order=1)
    Q, Qx, Qz = poly_bound(33), poly_bound(33, 1), poly_bound(33, z_order=1)
    rho = sum((abs(row[1]) for row in c), F(0))
    rhoz = amplitude/half*sum((j*j*abs(row[1]) for j, row in enumerate(c)), F(0))
    denominator = 1-strip*strip*P
    # D_R=x^2 Q+rho*(exp(x)-1-x).
    risk_x = 2*Q+strip*Qx+rho/(1-strip)
    risk_z = strip*(Qz+rhoz/(2*(1-strip)))
    # D_K=.25*x^2 P/(1+x^2 P), multiply by (x-rest) in F_x.
    call_x = F(.25)*((2*P+strip*Px)*(rest+strip)/denominator**2+strip*P/denominator)
    call_z = strip*F(.25)*Pz*(rest+strip)/denominator**2
    # Coefficients bound ||J_plus-J_minus||_* / |x| on the entire strip.
    zero_x_row = call_x+gain*risk_x+z_weight*(call_z+gain*risk_z)
    zero_h_row = adapt*gain*(risk_x+z_weight*risk_z)/h_weight
    zero_bound = max(zero_x_row, zero_h_row)
    width_low = F(float(F(-.12)-F(-1.)))
    width_high = F(float(F(.3)-F(.2)))
    lower_bound = 24*(1+strip/width_low)/width_low**2
    upper_bound = 24*(1+strip/width_high)/width_high**2
    common = F(8192)
    seam = F(1, 2**170)
    matrix_path_bound = F(2**57)
    mismatch = common*seam*matrix_path_bound
    pure_variational = F(1, 2**81)
    total_variational = F(1, 2**80)
    checks = {
        "chebyshev_real_domain": 0 < amplitude < half,
        "analytic_positive_call_denominator": denominator > 0,
        "zero_seam_jacobian_coefficient": zero_bound < common,
        "lower_seam_jacobian_coefficient": lower_bound < common,
        "upper_seam_jacobian_coefficient": upper_bound < common,
        "seam_tolerance_inside_derived_strip": seam < strip,
        "mismatch_power_identity": mismatch == F(1, 2**100),
        "conditional_combined_variational_budget": pure_variational+mismatch < total_variational,
    }
    bounds = {"strip": strip, "P_abs": P, "P_x_abs": Px, "P_z_abs": Pz,
              "Q_abs": Q, "Q_x_abs": Qx, "Q_z_abs": Qz, "rho_abs": rho, "rho_z_abs": rhoz,
              "denominator_lower": denominator,
              "zero_seam_x_row_coefficient": zero_x_row, "zero_seam_h_row_coefficient": zero_h_row,
              "zero_seam_jacobian_coefficient": zero_bound,
              "lower_seam_jacobian_coefficient": lower_bound,
              "upper_seam_jacobian_coefficient": upper_bound,
              "uniform_jacobian_mismatch_coefficient": common,
              "conditional_seam_band": seam,
              "conditional_approximate_matrix_path_norm": matrix_path_bound,
              "conditional_variational_wrong_branch_defect": mismatch,
              "conditional_pure_variational_defect": pure_variational,
              "conditional_total_variational_defect_target": total_variational}
    return {"schema": "hcsn-clean-seam-jacobian-mismatch-bounds-v1",
            "proof_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "table_sha256": TABLE_SHA, "static_checks_pass": all(checks.values()), "checks": checks,
            "bounds": {name: encoded(v) for name, v in bounds.items()},
            "scope": "An exact bound for adjacent analytic Jacobians on both sides of each seam. The conditional matrix-path defect also requires its stated norm and the whole wrong-branch path to remain in the stated band. No path, event or matrix approximation is computed here.",
            "whole_path_seam_band_verified": False, "variational_path_computed": False,
            "periodic_orbit_existence_proven": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("fresh static result required")
    result = derive()
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"static_checks_pass": result["static_checks_pass"],
                      "coefficients_display_only": {name: result["bounds"][name]["display_only"]
                          for name in ("zero_seam_jacobian_coefficient", "lower_seam_jacobian_coefficient",
                                       "upper_seam_jacobian_coefficient")},
                      "periodic_orbit_existence_proven": False}, indent=2))
    if not result["static_checks_pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
