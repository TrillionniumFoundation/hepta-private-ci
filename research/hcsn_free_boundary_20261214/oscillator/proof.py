"""Exact fixed-cache polynomial bounds and equilibrium sign certificates."""

from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent


def pack(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "approximate_display_only": float(value)}


def evaluate(coefficients, x):
    value = coefficients[-1]
    for coefficient in reversed(coefficients[:-1]):
        value = value * x + coefficient
    return value


def bernstein(coefficients, right):
    n = len(coefficients) - 1
    return [sum((coefficients[j] * right**j * Fraction(math.comb(k, j), math.comb(n, j))
                 for j in range(k + 1)), Fraction()) for k in range(n + 1)]


def derive():
    protocol = json.loads((HERE / "protocol.json").read_text())
    cache = json.loads((HERE / "centre_coefficients.json").read_text())
    identities = {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() == digest
                  for name, digest in protocol["source_sha256"].items()}
    c = list(map(Fraction, cache["coefficient_values"]))
    scale, rho = Fraction(cache["state_scale"]), c[1]
    low, high = map(Fraction, protocol["outer_interval"])
    margin, strength = map(Fraction, (protocol["guard"]["margin"], protocol["guard"]["strength"]))
    section, epsilon = map(Fraction, (protocol["section"], protocol["epsilon"]))
    p = [v / scale**j for j, v in enumerate(c[2:33])]
    r = [1 - rho, -rho] + [v / scale**j for j, v in enumerate(c[33:64])]
    pb, rb = bernstein(p, high), bernstein(r, high)
    call = section**2 * evaluate(p, section)
    risk = evaluate(r, section)
    risk_derivative = evaluate([j * r[j] for j in range(1, len(r))], section)
    restoring = 1 + Fraction(1, 4) * call / (1 + call)
    q_section = (section - low) * (high - section) / (-low * high)
    critical = (restoring + epsilon) / (-risk_derivative)
    q_floor = margin * (high - low - margin) / (-low * high)
    common = {"all_source_hashes_match": all(identities.values()), "rho_strictly_between_zero_and_one": 0 < rho < 1,
              "positive_side_P_strictly_positive": min(pb) > 0,
              "positive_side_risk_strictly_between_zero_and_one": 0 < min(rb) and max(rb) < 1,
              "negative_side_risk_strict_bounds_follow": 0 < rho < 1 and low < 0,
              "nonoverlapping_guard_collars": 0 < margin < (high - low) / 4,
              "section_strictly_in_inactive_region": low + 2 * margin < section < high - 2 * margin,
              "negative_risk_slope_at_equilibrium": risk_derivative < 0,
              "positive_clock_floor": q_floor > 0,
              "positive_recovery_rate": epsilon > 0}
    profiles = []
    for number in protocol["gains"]:
        gain = Fraction(number)
        raw_bound = Fraction(5, 4) * max(abs(low - section), abs(high - section)) + 2 * gain
        trace_unclocked = -restoring - gain * risk_derivative - epsilon
        trace = q_section * trace_unclocked
        determinant = q_section**2 * epsilon * restoring
        profiles.append({"gain": number, "exact": {k: pack(v) for k, v in {
            "equilibrium_h": gain * risk, "raw_force_abs_bound": raw_bound,
            "guard_dominance_gap": strength - raw_bound,
            "trace_before_clock": trace_unclocked, "trace": trace, "determinant": determinant,
            "discriminant": trace**2 - 4 * determinant}.items()},
            "checks": {"strict_rectangle_inward": gain > 0 and strength > raw_bound,
                       "unique_equilibrium_in_rectangle": 0 < risk < 1 and low + margin < section < high - margin,
                       "positive_determinant": determinant > 0,
                       "hyperbolic_repeller": trace > 0 and determinant > 0,
                       "locally_asymptotically_stable": trace < 0 and determinant > 0},
            "periodic_orbit_existence_via_PB": trace > 0 and determinant > 0 and strength > raw_bound and all(common.values())})
    selected = next(p for p in profiles if p["gain"] == protocol["selected_gain"])
    baseline = next(p for p in profiles if p["gain"] == protocol["comparison_gain"])
    passed = all(common.values()) and selected["periodic_orbit_existence_via_PB"] and baseline["checks"]["locally_asymptotically_stable"]
    return {"schema": "hcsn-autonomous-oscillator-exact-inequalities-v1", "status": "pass" if passed else "fail",
            "protocol_sha256": hashlib.sha256((HERE / "protocol.json").read_bytes()).hexdigest(),
            "source_identities": identities, "common_checks": common,
            "exact_common": {k: pack(v) for k, v in {
                "rho": rho, "bernstein_P_lower": min(pb), "bernstein_risk_lower": min(rb), "bernstein_risk_upper": max(rb),
                "call_at_section": call, "risk_at_section": risk, "risk_derivative_at_section": risk_derivative,
                "restoring_at_section": restoring, "critical_gain": critical, "clock_at_section": q_section,
                "q_uniform_lower_bound": q_floor}.items()}, "profiles": profiles,
            "interpretation": "The exact inequalities plus the C1 trapping-rectangle/repeller argument in README imply at least one nonconstant periodic orbit for the selected field. Python is not a formal verifier of Poincare-Bendixson.",
            "scope": "Fixed saved approximate centre-cache coefficients as real constants, isolated autonomous cell, fixed gain and epsilon. No unique cycle, global-cycle uniqueness, rate, Hopf nondegeneracy, coupled-network, full-financial-model, floating-trajectory, learning, or hardware claim.",
            "baseline_caveat": "A locally stable equilibrium at gain1.62 does not exclude other periodic orbits elsewhere."}


if __name__ == "__main__":
    result = derive()
    with (HERE / "proof.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"status": result["status"], "checks": result["common_checks"],
                      "critical_gain": result["exact_common"]["critical_gain"]["approximate_display_only"]}, indent=2))
    if result["status"] != "pass":
        raise SystemExit(1)
