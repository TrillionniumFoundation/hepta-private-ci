#!/usr/bin/env python3
"""Certify a captured step against declared rational reference coefficients.

No model execution, matrix inversion, nonlinear-rate evaluation, or origin
authentication occurs here. The proof in hcsn_review.md supplies the stochastic
transfer lemma. Every value used in the residual is parsed exactly.
"""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

from check_age_reset import decode_f32


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rationals(value, size):
    require(isinstance(value, list) and len(value) == size, "wrong coefficient shape")
    require(all(isinstance(v, str) and len(v) <= 256 for v in value),
            "reference coefficients must be bounded exact rational strings")
    return [F(v) for v in value]


def verify(trace, trace_sha256):
    require(trace.get("schema") == "hepta.hcsn.step-arithmetic-trace.v1", "unknown trace schema")
    n = trace.get("active_dimension")
    require(isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= 4096,
            "unsupported active dimension")
    require(trace.get("reference_kind") == "declared_exact_rational_coefficients",
            "this verifier cannot certify transcendental/reference-rate provenance")
    require(isinstance(trace.get("time_step"), str) and len(trace["time_step"]) <= 256,
            "time step must be an exact rational string")
    h = F(trace["time_step"])
    up = rationals(trace["reference_up"], n)
    down = rationals(trace["reference_down"], n)
    reset = rationals(trace["reference_reset"], n)
    require(h > 0 and min(up + down) >= 0 and up[-1] == 0,
            "invalid substochastic active generator")
    require(min(reset) >= 0 and sum(reset) == 1, "invalid reset probability vector")
    state = decode_f32(trace["input_state_f32"], [n + 2])
    solved = decode_f32(trace["solved_active_f32"], [n])
    observed = decode_f32(trace["output_state_f32"], [n + 2])
    rho = []
    for i in range(n):
        kv = (1 + h * (up[i] + down[i])) * solved[i]
        if i:
            kv -= h * up[i - 1] * solved[i - 1]
        if i + 1 < n:
            kv -= h * down[i + 1] * solved[i + 1]
        rho.append(state[i] - kv)
    q_p = [observed[i] - solved[i] - reset[i] * state[n] for i in range(n)]
    q_0 = observed[n] - state[n + 1]
    q_1 = observed[n + 1] - h * down[0] * solved[0]
    l1 = lambda v: sum(map(abs, v), F(0))
    eta = (l1(rho) + l1(q_p) + abs(q_0) + abs(q_1)) / 2
    mass_before, mass_after = sum(state), sum(observed)
    require(abs(mass_after - mass_before) <= 2 * eta,
            "exact mass consistency check failed")
    # Do not silently claim the supplied vectors came from any native execution.
    return {
        "schema": "hepta.hcsn.step-arithmetic-receipt.v1",
        "trace_sha256": trace_sha256,
        "active_dimension": n,
        "reference_kind": trace["reference_kind"],
        "verified": True,
        "certified_claim": "half-L1 distance from the observed output to A_ref(input) is at most eta_verified",
        "eta_verified": str(eta),
        "residual_l1": str(l1(rho)), "reset_addition_defect_l1": str(l1(q_p)),
        "age_shift_defect": str(q_0), "escape_defect": str(q_1),
        "input_mass_exact": str(mass_before), "output_mass_exact": str(mass_after),
        "mass_drift_exact": str(mass_after - mass_before),
        "input_is_probability_vector": min(state) >= 0 and mass_before == 1,
        "output_is_probability_vector": min(observed) >= 0 and mass_after == 1,
        "coefficient_arithmetic": "Fraction exact rationals; linear number of vector arithmetic operations",
        "reference_rate_matches_original_nonlinear_model_proved": False,
        "trace_origin_authenticated": False,
        "drive_error_nu_certified": False,
        "metadata_unverified": trace.get("metadata", {}),
        "model_forward_calls": 0, "fits": 0, "new_task_samples": 0,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("trace", type=Path)
    args = parser.parse_args()
    raw = args.trace.read_bytes()
    require(len(raw) <= 8 * 1024 * 1024, "trace exceeds bounded parser limit")
    trace = json.loads(raw)
    result = verify(trace, hashlib.sha256(raw).hexdigest())
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
