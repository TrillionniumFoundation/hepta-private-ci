"""Exact rational inequalities conditional on the bound in the parent certificate."""

from fractions import Fraction
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def unpack(value):
    return Fraction(int(value["numerator"]), int(value["denominator"]))


def pack(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "approximate_display_only": float(value)}


def derive():
    protocol = json.loads((HERE / "protocol.json").read_text())
    sources = protocol["source_sha256"]
    identities = {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() == digest
                  for name, digest in sources.items()}
    parent = json.loads((HERE.parent / "bounded_clock_invariance_v1.json").read_text())
    original = json.loads((HERE.parent / "bounded_clock_protocol_v1.json").read_text())
    linked = {name: sources["../" + name] == digest
              for name, digest in parent["sources"].items() if "../" + name in sources}
    bounds = {name: unpack(value) for name, value in parent["clock_bounds"].items()}
    low, high = map(Fraction, original["domain"])
    margin, strength = map(Fraction, (protocol["guard"]["margin"], protocol["guard"]["strength"]))
    width, denominator = high - low, -low * high
    factor = width / denominator
    raw_bound = bounds["xi_dot_abs_max"] / bounds["coordinate_factor"]
    inner_low, inner_high = low + margin, high - margin
    q_min = margin * (width - margin) / denominator
    checks = {
        "all_available_source_hashes_match": all(identities.values()) and all(linked.values()),
        "parent_certificate_reports_pass": parent["status"] == "pass" and all(parent["checks"].values()),
        "same_domain_as_parent": low == bounds["low"] and high == bounds["high"],
        "coordinate_factor_identity": factor == bounds["coordinate_factor"],
        "raw_relative_bound_identity": raw_bound == bounds["raw_adot_abs_max"]
            + bounds["boundary_z_abs_max"] * bounds["raw_zdot_abs_max"],
        "positive_nonoverlapping_collars": 0 < margin < width / 4,
        "strict_inward_dominance": strength > raw_bound,
        "clock_uniformly_positive": q_min > 0,
        "declared_initial_margins_inside": all(inner_low <= Fraction(x) <= inner_high
            for x in original["relative_initial"][0::3]),
        "declared_recovery_inside": all(0 <= Fraction(h) <= bounds["recovery_abs_max"]
            for h in original["relative_initial"][1::3]),
        "declared_adaptation_inside": all(abs(Fraction(z)) <= bounds["adaptation_abs_max"]
            for z in original["relative_initial"][2::3]),
        "theta_profile_unchanged": protocol["theta"] == original["theta"]}
    values = {"low": low, "high": high, "margin": margin, "strength": strength,
              "inner_low": inner_low, "inner_high": inner_high,
              "central_low": low + 2 * margin, "central_high": high - 2 * margin,
              "raw_relative_rate_abs_bound": raw_bound, "dominance_gap": strength - raw_bound,
              "q_uniform_lower_bound": q_min,
              "inward_relative_velocity_lower_bound": q_min * (strength - raw_bound),
              "new_coordinate_rate_abs_bound": factor * (raw_bound + strength)}
    result = {"schema": "hcsn-guarded-clock-exact-inequalities-v1", "checks": checks,
              "status": "pass" if all(checks.values()) else "fail",
              "protocol_sha256": hashlib.sha256((HERE / "protocol.json").read_bytes()).hexdigest(),
              "source_identities": identities, "parent_linked_identities": linked,
              "exact_values": {name: pack(value) for name, value in values.items()},
              "assumptions": [
                  "The parent exact certificate's approximate-field bounds remain assumptions here; its upstream Chebyshev proofs are not rederived.",
                  "The original parameter guard and comparison bounds on h,z hold, and the initial margins are in the inner interval.",
                  "Real arithmetic, the stated fixed field and guard, and C1 solutions; no binary64 trajectory-error certificate."],
              "conclusion": "The inner margin interval is positively invariant; every per-cell clock is at least q_min for all forward time. This excludes starvation caused solely by approach to the outer chart boundary.",
              "not_proved": ["recurring threshold crossings", "nonvanishing state velocity or gradients", "task accuracy", "training speed", "hardware energy", "true financial-field approximation"]}
    return result


if __name__ == "__main__":
    result = derive()
    with (HERE / "proof.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"status": result["status"], "checks": result["checks"]}, indent=2))
    if result["status"] != "pass":
        raise SystemExit(1)
