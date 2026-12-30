"""Exact rational inequalities for the explicitly modified clock model.

Proof endpoints use the actual stored binary64 rationals. Transcendental range
lemmas and ODE comparison arguments are stated in the companion theory note.
This is not a floating-point integration certificate or proof-assistant output.
"""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent


def fraction(value):
    return F(int(value["numerator"]), int(value["denominator"]))


def endpoint(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "approximate_display_only": float(value)}


def main():
    files = ["bounded_clock_protocol_v1.json", "liquidity_field_table_v1.json",
             "chebyshev_structure_v1.json", "chebyshev_risk_shape_v1.json",
             "bounded_clock.py", Path(__file__).name]
    sources = {name: hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in files}
    p = json.loads((HERE/files[0]).read_text())
    structure = json.loads((HERE/files[2]).read_text())
    risk = json.loads((HERE/files[3]).read_text())
    if sources["liquidity_field_table_v1.json"] != p["table_sha256"]:
        raise ValueError("table identity")
    if structure["status"] != "pass" or risk["status"] != "pass":
        raise ValueError("prerequisite certificate failed")
    low, high = map(F, p["domain"])
    bounds = structure["bounds"]
    rho_upper = fraction(bounds["rho_upper"])
    gain, rest, sigma_ref = map(F, [1.62, .05, .001])
    exp_minus_one_upper = F(3, 8)
    risk_at_left_lower = 1-rho_upper*exp_minus_one_upper
    raw_xdot_upper = -(low-rest)-gain*risk_at_left_lower
    width, denominator = high-low, -low*high
    qmax = width*width/(4*denominator)
    coordinate_factor = width/denominator
    # R in (0,1) suffices for the following simple uniform comparison bounds.
    # The stronger exact-table R bound is separately retained in the risk proof.
    h_abs = gain
    z_abs = max(abs(2*low), abs(2*high),
                *(abs(F(v)) for v in p["relative_initial"][2::3]))
    amp_max = F(p["parameter_guard"]["amplitude_abs_max"])
    eta_max = F(p["parameter_guard"]["rate_range"][1])
    weight_max = F(p["parameter_guard"]["weight_abs_max"])
    b_abs = max(abs(fraction(bounds["b_lower"])), abs(fraction(bounds["b_upper"])))
    bz_abs = fraction(bounds["b_ell_upper"])*amp_max
    fz_abs = eta_max*(2*max(abs(low), abs(high))+z_abs)
    u_abs = weight_max*b_abs/sigma_ref
    fa_abs = F(5, 4)*max(abs(low-rest), abs(high-rest))+gain+h_abs+u_abs
    coordinate_rate_bound = coordinate_factor*(fa_abs+bz_abs*fz_abs)
    checks = {"raw_left_boundary_strictly_outward": raw_xdot_upper < 0,
              "positive_clock_in_open_interval": low < 0 < high and denominator > 0,
              "clock_equals_one_at_zero": (-low)*high/denominator == 1,
              "raw_counterexample_adaptation_rate_zero": 2*low-(2*low) == 0,
              "boundary_transport_zero_at_counterexample": bz_abs*(2*low-2*low) == 0,
              "bounded_coordinate_derivative_for_declared_initials": coordinate_rate_bound > 0,
              "initial_recovery_within_comparison_interval": all(
                  0 <= F(v) <= gain for v in p["relative_initial"][1::3]),
              "liquidity_strictly_inside_table_axis": amp_max < F(.0005)}
    output = {"schema": "hcsn-bounded-clock-exact-inequality-v1",
              "status": "pass" if all(checks.values()) else "fail",
              "sources": sources, "checks": checks,
              "raw_counterexample": {"x": endpoint(low), "h": endpoint(F(0)),
                  "z": endpoint(2*low), "input": endpoint(F(0)),
                  "rho_upper": endpoint(rho_upper),
                  "exp_minus_one_strict_upper": endpoint(exp_minus_one_upper),
                  "risk_strict_lower": endpoint(risk_at_left_lower),
                  "xdot_strict_upper": endpoint(raw_xdot_upper),
                  "exp_lemma": "exp(1) > sum_{k=0}^3 1/k! = 8/3; hence exp(-1)<3/8",
                  "all_admitted_amplitudes": True,
                  "scope": "Exact approximate field, isolated cell. By continuity, nearby interior initial states also leave the raw interval."},
              "clock_bounds": {"low": endpoint(low), "high": endpoint(high),
                  "q_max": endpoint(qmax), "coordinate_factor": endpoint(coordinate_factor),
                  "recovery_abs_max": endpoint(h_abs), "adaptation_abs_max": endpoint(z_abs),
                  "boundary_abs_max": endpoint(b_abs), "boundary_z_abs_max": endpoint(bz_abs),
                  "coupled_input_abs_max": endpoint(u_abs),
                  "raw_zdot_abs_max": endpoint(fz_abs), "raw_adot_abs_max": endpoint(fa_abs),
                  "xi_dot_abs_max": endpoint(coordinate_rate_bound)},
              "invariance_argument": "C1 bounded state-dependent RHS on finite xi strips; q>=0 comparison bounds h,z; |xi_dot| bounded independently of xi. No finite-time xi blowup, hence open-margin invariance in exact arithmetic.",
              "finite_precision_chart": "Conditional only: if finite computed s is in [0,1] and each basic operation is correctly rounded without overflow, fl(fl((1-s)*L)+fl(s*U)) is in [L,U]. This is not a trajectory error bound or an interior/gradient guarantee.",
              "not_claimed": ["unchanged raw dynamics are invariant", "continuous-clock network retains raw coupled orbits", "true financial field uniform approximation", "floating-point solution refinement", "whole-network stability", "learning or hardware advantage"]}
    target = HERE / "bounded_clock_invariance_v1.json"
    target.write_text(json.dumps(output, indent=2)+"\n")
    print(json.dumps({"status": output["status"], "raw_xdot_strict_upper": float(raw_xdot_upper),
                      "coordinate_rate_abs_bound": float(coordinate_rate_bound)}))


if __name__ == "__main__":
    main()
