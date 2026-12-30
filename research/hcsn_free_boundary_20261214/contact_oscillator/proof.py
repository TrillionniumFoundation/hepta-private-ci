"""Exact contact-equilibrium signs, inheriting the hash-bound cache bounds."""

from fractions import Fraction
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent / "oscillator"


def pack(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "approximate_display_only": float(value)}


def unpack(value):
    return Fraction(int(value["numerator"]), int(value["denominator"]))


def derive():
    protocol = json.loads((HERE / "protocol.json").read_text())
    parent_protocol_bytes = (PARENT / "protocol.json").read_bytes()
    parent_protocol = json.loads(parent_protocol_bytes)
    parent_proof = json.loads((PARENT / "proof.json").read_text())
    cache = json.loads((PARENT / "centre_coefficients.json").read_text())
    identities = {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() == digest
                  for name, digest in protocol["source_sha256"].items()}
    inherited_identities = {name: hashlib.sha256((PARENT / name).read_bytes()).hexdigest() == digest
                            for name, digest in parent_protocol["source_sha256"].items()}
    rho = Fraction(cache["coefficient_values"][1])
    gain, epsilon = map(Fraction, (protocol["gain"], protocol["epsilon"]))
    low, high = map(Fraction, protocol["outer_interval"])
    margin, strength = map(Fraction, (protocol["guard"]["margin"], protocol["guard"]["strength"]))
    inherited = parent_proof["exact_common"]
    q0 = (-low) * high / (-low * high)
    q_floor = margin * (high - low - margin) / (-low * high)
    trace = q0 * (-1 + gain * rho - epsilon)
    determinant = q0**2 * epsilon
    raw_bound = Fraction(5, 4) * max(abs(low), abs(high)) + 2 * gain
    checks = {"all_source_hashes_match": all(identities.values()) and all(inherited_identities.values()),
              "parent_proof_bound_to_protocol": parent_proof["protocol_sha256"] == hashlib.sha256(parent_protocol_bytes).hexdigest(),
              "parent_field_bounds_pass": parent_proof["status"] == "pass" and all(parent_proof["common_checks"].values()),
              "cache_rho_matches_inherited_proof": rho == unpack(inherited["rho"]),
              "inherited_positive_call_and_strict_risk_bounds": unpack(inherited["bernstein_P_lower"]) > 0
                   and 0 < unpack(inherited["bernstein_risk_lower"])
                   and unpack(inherited["bernstein_risk_upper"]) < 1 and 0 < rho < 1,
              "zero_contact_section": protocol["section"] == 0,
              "contact_strictly_inside_inactive_guard_region": low + 2 * margin < 0 < high - 2 * margin,
              "same_domain_guard_and_recovery_as_parent": protocol["outer_interval"] == parent_protocol["outer_interval"]
                   and protocol["guard"] == parent_protocol["guard"] and protocol["epsilon"] == parent_protocol["epsilon"],
              "nonoverlapping_collars_and_positive_clock": 0 < margin < (high - low) / 4 and q_floor > 0,
              "strict_guard_dominance": strength > raw_bound,
              "positive_gain_and_recovery": gain > 0 and epsilon > 0,
              "hyperbolic_repeller": trace > 0 and determinant > 0,
              "repelling_node": trace**2 - 4 * determinant > 0,
              "initial_in_rectangle": low + margin <= Fraction(protocol["initial"][0]) <= high - margin
                    and 0 <= Fraction(protocol["initial"][1]) <= gain}
    exact = {"rho": rho, "equilibrium_x": Fraction(), "equilibrium_h": gain * (1 - rho),
             "restoring_at_contact": Fraction(1), "risk_derivative_at_contact": -rho,
             "clock_at_contact": q0, "critical_gain": (1 + epsilon) / rho,
             "trace": trace, "determinant": determinant, "discriminant": trace**2 - 4 * determinant,
             "raw_force_abs_bound": raw_bound, "guard_dominance_gap": strength - raw_bound,
             "q_uniform_lower_bound": q_floor, "inner_low": low + margin, "inner_high": high - margin}
    return {"schema": "hcsn-zero-contact-oscillator-exact-signs-v1", "status": "pass" if all(checks.values()) else "fail",
            "protocol_sha256": hashlib.sha256((HERE / "protocol.json").read_bytes()).hexdigest(),
            "source_identities": identities, "inherited_source_identities": inherited_identities,
            "checks": checks, "exact": {name: pack(value) for name, value in exact.items()},
            "argument": "C1 strictly trapping rectangle and unique hyperbolic repelling equilibrium imply a nonconstant periodic orbit by Poincare-Bendixson. The period integral of d(x+h/epsilon)/dt=q*(-kappa*x+guard) forces both signs of x. At x=0 zero xdot would be the equilibrium, so crossings are transverse.",
            "scope": "Real saved-cache autonomous isolated field, fixed parameters, admitted initial rectangle. No C2 requirement, unique-cycle, stability-rate, coupled-network, biological, learning, hardware, or floating-trajectory guarantee."}


if __name__ == "__main__":
    result = derive()
    with (HERE / "proof.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"status": result["status"], "values": {name: value["approximate_display_only"]
                      for name, value in result["exact"].items()}}, indent=2))
    if result["status"] != "pass":
        raise SystemExit(1)
