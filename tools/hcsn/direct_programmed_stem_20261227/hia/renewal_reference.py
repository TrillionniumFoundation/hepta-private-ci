#!/usr/bin/env python3
"""Host FP64 coefficients and an exact-integer oracle for the native Q30 cell.

This is a finite numerical primitive witness, not a foundation-model trainer.
Coefficient construction uses the host's math library. The retained HIA source
performs only guarded integer affine state updates, with both outputs computed
from the same old state.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path
import random


SCALE = 1 << 30
HALF = SCALE >> 1


def renewal_coefficients(c, p, f, dt):
    """Return (db, g, rb, da, ra) for the frozen-rate two-state ODE."""
    if not all(math.isfinite(x) and 0 <= x <= 1 for x in (c, p, f)):
        raise ValueError("c, p and f must be finite in [0, 1]")
    if not math.isfinite(dt) or not 0.05 <= dt <= 1:
        raise ValueError("dt must be finite in [0.05, 1]")
    rate = 0.75
    lam = 0.5 + f
    ae = 0.5 / lam
    be = (3 * c + 9 * p + 4 * ae * f) / 16
    da = math.exp(-lam * dt)
    db = math.exp(-rate * dt)
    delta = lam - rate
    integral = db * dt if delta == 0 else db * (-math.expm1(-delta * dt)) / delta
    g = 0.25 * rate * f * integral
    rb = -math.expm1(-rate * dt) * be - g * ae
    ra = -math.expm1(-lam * dt) * ae
    result = (db, g, rb, da, ra)
    if not all(0 <= value <= 1 for value in result):
        raise ArithmeticError("host coefficient leaves the nonnegative unit domain")
    if db + g + rb > 1 + 2e-15 or da + ra > 1 + 2e-15:
        raise ArithmeticError("host affine row is not substochastic")
    return result


def quantize_coefficients(coefficients):
    """Floor coefficients; the conservative row guards are checked exactly."""
    db, g, rb, da, ra = tuple(math.floor(x * SCALE) for x in coefficients)
    if min(db, g, rb, da, ra) < 0 or max(db, g, rb, da, ra) > SCALE:
        raise ArithmeticError("Q30 coefficient out of range")
    if db + g + rb > SCALE or da + ra > SCALE:
        raise ArithmeticError("Q30 affine row exceeds one")
    return db, g, rb, da, ra


def _check_unit(*values):
    if not all(type(value) is int and 0 <= value <= SCALE for value in values):
        raise ValueError("Q30 argument outside [0, 2**30]")


def boundary_step_q30(b, a, db, g, rb):
    _check_unit(b, a, db, g, rb)
    if db + g + rb > SCALE:
        raise ValueError("boundary affine row exceeds one")
    return (db * b + g * a + rb * SCALE + HALF) >> 30


def ready_step_q30(a, da, ra):
    _check_unit(a, da, ra)
    if da + ra > SCALE:
        raise ValueError("ready affine row exceeds one")
    return (da * a + ra * SCALE + HALF) >> 30


def step_q30(b, a, coefficients):
    db, g, rb, da, ra = coefficients
    return boundary_step_q30(b, a, db, g, rb), ready_step_q30(a, da, ra)


def build_documents(source_path):
    cases = []
    observations = []
    local_errors = []
    rng = random.Random(20261227)

    def record_pair(b, a, physical, kind):
        coefficients = renewal_coefficients(*physical)
        q = quantize_coefficients(coefficients)
        db, g, rb, da, ra = q
        b_next, a_next = step_q30(b, a, q)
        for function, arguments, answer in (
            ("boundary_step_q30", [b, a, db, g, rb], b_next),
            ("ready_step_q30", [a, da, ra], a_next),
        ):
            cases.append({"function": function, "arguments": arguments,
                          "expected": {"status": "returned", "values": [answer]}})
        fdb, fg, frb, fda, fra = coefficients
        b_reference = fdb * (b / SCALE) + fg * (a / SCALE) + frb
        a_reference = fda * (a / SCALE) + fra
        errors = [abs(b_next / SCALE - b_reference), abs(a_next / SCALE - a_reference)]
        if errors[0] > 3.5 / SCALE + 1e-15 or errors[1] > 2.5 / SCALE + 1e-15:
            raise AssertionError("local Q30 coefficient-and-rounding error exceeds its bound")
        local_errors.append(errors)
        observations.append({"kind": kind, "physical_c_p_f_dt": physical,
                             "coefficients_fp64": coefficients, "coefficients_q30": q,
                             "state_q30": [b, a], "next_q30": [b_next, a_next],
                             "local_abs_error": errors})
        return b_next, a_next

    controls = [
        (0, 0, 0, 0.05), (1, 1, 1, 1), (0, 0, 1, 1), (1, 1, 0, 1),
        (0, 1, 0.25, 0.05), (1, 0, 0.25, 1), (0.2, 0.7, 0.25, 0.4),
        (0.8, 0.1, 0.25 - 1e-12, 0.4), (0.8, 0.1, 0.25 + 1e-12, 0.4),
        (0.33, 0.66, 0.1, 0.2), (0.9, 0.5, 0.9, 0.9), (0.5, 0.5, 0.5, 0.5),
    ]
    states = [(0, 0), (SCALE, 0), (0, SCALE), (SCALE, SCALE),
              (SCALE // 2, SCALE // 2), (SCALE // 7, 5 * SCALE // 7)]
    for physical in controls:
        for b, a in states:
            record_pair(b, a, physical, "boundary_and_resonance")
    for _ in range(64):
        physical = tuple(rng.random() for _ in range(3)) + (0.05 + 0.95 * rng.random(),)
        record_pair(rng.randrange(SCALE + 1), rng.randrange(SCALE + 1), physical, "random")

    chain = []
    b, a = SCALE // 3, 2 * SCALE // 3
    b_ref, a_ref = b / SCALE, a / SCALE
    chain_bound = 0.0
    for index in range(64):
        physical = tuple(rng.random() for _ in range(3)) + (0.05 + 0.95 * rng.random(),)
        fdb, fg, frb, fda, fra = renewal_coefficients(*physical)
        old_b_ref, old_a_ref = b_ref, a_ref
        b_ref, a_ref = fdb * old_b_ref + fg * old_a_ref + frb, fda * old_a_ref + fra
        b, a = record_pair(b, a, physical, "chain")
        contraction = max(fdb + fg, fda)
        chain_bound = contraction * chain_bound + 3.5 / SCALE
        error = max(abs(b / SCALE - b_ref), abs(a / SCALE - a_ref))
        if error > chain_bound + 1e-14:
            raise AssertionError("chain differs from the host reference beyond its bound")
        chain.append({"step": index + 1, "state_q30": [b, a],
                      "reference_fp64": [b_ref, a_ref], "max_abs_error": error,
                      "conservative_error_bound": chain_bound})

    invalid = []
    for index in range(5):
        args = [0, 0, 0, 0, 0]
        args[index] = SCALE + 1
        invalid.append(("boundary_step_q30", args))
    invalid += [("boundary_step_q30", [0, 0, SCALE, 1, 0]),
                ("boundary_step_q30", [0, 0, 0, 1, SCALE]),
                ("boundary_step_q30", [0, (1 << 64) - 1, 0, 0, 0])]
    for index in range(3):
        args = [0, 0, 0]
        args[index] = SCALE + 1
        invalid.append(("ready_step_q30", args))
    invalid += [("ready_step_q30", [0, SCALE, 1]),
                ("ready_step_q30", [(1 << 64) - 1, 0, 0])]
    for function, arguments in invalid:
        try:
            globals()[function](*arguments)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid integer input was accepted")
        cases.append({"function": function, "arguments": arguments,
                      "expected": {"status": "trapped"}})

    workload = {"schema": "hepta.hia.agent.workload.v1", "cases": cases,
                "warmup_iterations": 0, "repetitions": 1}
    objective = {"schema": "hepta.hia.agent.objective.v1", "metric": "artifact_bytes",
                 "required_claims": ["core_admission", "encoding_check"],
                 "allow_unchanged": True, "min_improvement_ratio": 0.0}
    cost_policy = {"schema": "hepta.hia.agent.cost-policy.v1", "expected_invocations": "0",
                   "external_costs": {"discovery_wall_ns": None, "model_tokens": None,
                                      "model_wall_ns": None}, "external_costs_complete": False}
    validation = {
        "schema": "hcsn.direct-programmed.hia-q30.reference.v1",
        "source_sha256": hashlib.sha256(source_path.read_bytes()).hexdigest(),
        "scope": "Host FP64 coefficients; exact-integer HIA oracle; finite numerical cases.",
        "scale": SCALE, "valid_case_count": len(cases) - len(invalid),
        "trap_case_count": len(invalid), "case_count": len(cases),
        "local_abs_error_max_boundary": max(x[0] for x in local_errors),
        "local_abs_error_max_ready": max(x[1] for x in local_errors),
        "local_abs_error_bound_boundary": 3.5 / SCALE,
        "local_abs_error_bound_ready": 2.5 / SCALE,
        "chain_steps": len(chain), "chain_abs_error_max": max(x["max_abs_error"] for x in chain),
        "chain_error_bound_final": chain[-1]["conservative_error_bound"],
        "chain": chain, "observations": observations,
    }
    return {"workload.json": workload, "objective.json": objective,
            "cost_policy.json": cost_policy, "reference_validation.json": validation}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    arguments = parser.parse_args()
    documents = build_documents(Path(__file__).with_name("renewal_q30.hiaasm"))
    arguments.output_dir.mkdir(parents=True, exist_ok=True)
    for name, value in documents.items():
        (arguments.output_dir / name).write_text(json.dumps(value, indent=2) + "\n")
    (arguments.output_dir / "workload.exact.retained.json").write_text(
        json.dumps(documents["workload.json"], separators=(",", ":"))
    )
    result = documents["reference_validation.json"]
    print(json.dumps({key: value for key, value in result.items()
                      if key not in ("chain", "observations")}, indent=2))


if __name__ == "__main__":
    main()
