#!/usr/bin/env python3
"""Exact rational checks of the HCSN arithmetic-error contract.

This is a scalar binary32 operation emulator, not a native HCSN/network run.
Rates are declared finite rational fixtures; Bernoulli/expm1/tanh and compiler
identity are deliberately outside its scope. No floating tolerance is used.
"""
import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import struct

from check_age_reset import EXPECTED_SHA256, decode_f32
from verify_trace import verify as verify_trace_receiver


def require(condition, message):
    if not condition:
        raise ArithmeticError(message)


def power2(n):
    return F(1 << n) if n >= 0 else F(1, 1 << (-n))


def nearest_even_positive(x):
    q, r = divmod(x.numerator, x.denominator)
    return q + int(2 * r > x.denominator or (2 * r == x.denominator and q % 2))


def f32(x):
    """Exact real value after IEEE binary32 round-to-nearest, ties-to-even.

    Gradual underflow is implemented. Overflow is a hard error. Signed zero
    is collapsed because this checker compares real-valued state errors.
    """
    x = F(x)
    if not x:
        return F(0)
    sign = -1 if x < 0 else 1
    x = abs(x)
    e = x.numerator.bit_length() - x.denominator.bit_length()
    if x < power2(e):
        e -= 1
    if e < -126:
        return sign * nearest_even_positive(x / power2(-149)) * power2(-149)
    require(e <= 127, "binary32 overflow")
    significand = nearest_even_positive(x / power2(e - 23))
    if significand == 1 << 24:
        significand >>= 1
        e += 1
    require(e <= 127, "binary32 rounding overflow")
    return sign * significand * power2(e - 23)


def bits(x):
    require(f32(x) == x, "trace value is not binary32")
    return struct.pack("<f", float(x)).hex()


def exact_strings(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {k: exact_strings(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [exact_strings(v) for v in value]
    return value


def l1(x):
    return sum(map(abs, x), F(0))


def matvec(a, x):
    return [sum((v * w for v, w in zip(row, x)), F(0)) for row in a]


def inverse_exact(a):
    """Independent Gauss-Jordan reference, not the Thomas implementation."""
    n = len(a)
    aug = [list(row) + [F(i == j) for j in range(n)] for i, row in enumerate(a)]
    for j in range(n):
        pivot = next((i for i in range(j, n) if aug[i][j]), None)
        require(pivot is not None, "singular reference operator")
        aug[j], aug[pivot] = aug[pivot], aug[j]
        scale = aug[j][j]
        aug[j] = [v / scale for v in aug[j]]
        for i in range(n):
            if i != j:
                scale = aug[i][j]
                aug[i] = [v - scale * w for v, w in zip(aug[i], aug[j])]
    return [row[n:] for row in aug]


def reference_operator(up, down, h):
    n = len(up)
    require(n > 0 and len(down) == n and up[-1] == 0, "bad rate dimensions/top boundary")
    require(h > 0 and min(up + down) >= 0, "reference rates/time are invalid")
    k = [[F(0) for _ in range(n)] for _ in range(n)]
    for j in range(n):
        k[j][j] = 1 + h * (up[j] + down[j])
        if j + 1 < n:
            k[j + 1][j] = -h * up[j]
        if j:
            k[j - 1][j] = -h * down[j]
    r = inverse_exact(k)
    escape = [h * down[0] * r[0][j] for j in range(n)]
    require(min(v for row in r for v in row) >= 0 and min(escape) >= 0,
            "reference transfer is not nonnegative")
    for j in range(n):
        require(sum(r[i][j] for i in range(n)) + escape[j] == 1,
                "active-plus-escape transfer is not column stochastic")
        require(matvec(k, [r[i][j] for i in range(n)]) == [F(i == j) for i in range(n)],
                "independent inverse identity failed")
    return k, r, escape


def thomas_f32(up, down, p, h):
    """Operation order of the pinned scalar solve32, explicit per-op rounding."""
    diagonal = [f32(1 + f32(h * f32(a + b))) for a, b in zip(up, down)]
    lower = [-f32(h * x) for x in up[:-1]]
    upper = [-f32(h * x) for x in down[1:]]
    value = list(p)
    pivot_min = min(diagonal)
    for k in range(1, len(p)):
        require(diagonal[k - 1] > 0, "nonpositive observed pivot")
        factor = f32(lower[k - 1] / diagonal[k - 1])
        diagonal[k] = f32(diagonal[k] - f32(factor * upper[k - 1]))
        value[k] = f32(value[k] - f32(factor * value[k - 1]))
        pivot_min = min(pivot_min, diagonal[k])
    require(diagonal[-1] > 0, "nonpositive last observed pivot")
    value[-1] = f32(value[-1] / diagonal[-1])
    for k in range(len(p) - 2, -1, -1):
        value[k] = f32(f32(value[k] - f32(upper[k] * value[k + 1])) / diagonal[k])
    return value, pivot_min


def step_f32(up, down, h, reset, state):
    n = len(up)
    require(len(state) == n + 2 and len(reset) == n and sum(reset) == 1,
            "bad reset/state dimensions")
    require(min(reset) >= 0, "negative reset")
    for x in up + down + [h] + reset + state:
        require(f32(x) == x, "emulator input is not an exact finite binary32 value")
    v, pivot_min = thomas_f32(up, down, state[:n], h)
    event = f32(f32(h * down[0]) * v[0])
    output = [f32(v[i] + f32(reset[i] * state[n])) for i in range(n)]
    return v, output + [state[n + 1], event], pivot_min


def certify(up, down, h, reset, state, v, observed, reference=None):
    n = len(up)
    k, r, escape = reference or reference_operator(up, down, h)
    p, a0, a1 = state[:n], state[n], state[n + 1]
    ideal_active = matvec(r, p)
    ideal = [ideal_active[i] + reset[i] * a0 for i in range(n)]
    ideal += [a1, sum((escape[i] * p[i] for i in range(n)), F(0))]
    rho = [a - b for a, b in zip(p, matvec(k, v))]
    q_p = [observed[i] - (v[i] + reset[i] * a0) for i in range(n)]
    q_0 = observed[n] - a1
    q_1 = observed[n + 1] - h * down[0] * v[0]
    r_rho = matvec(r, rho)
    l_rho = r_rho + [sum((escape[i] * rho[i] for i in range(n)), F(0))]
    require(l1(l_rho) <= l1(rho), "column-stochastic residual transfer bound failed")
    error = [observed[i] - ideal[i] for i in range(n + 2)]
    reconstructed = [-r_rho[i] + q_p[i] for i in range(n)]
    reconstructed += [q_0, -l_rho[-1] + q_1]
    require(error == reconstructed, "exact arithmetic-defect decomposition failed")
    eta = (l1(rho) + l1(q_p) + abs(q_0) + abs(q_1)) / 2
    error_norm = l1(error) / 2
    require(error_norm <= eta, "verified half-L1 bound failed")
    mass_defect = sum(observed) - sum(state)
    require(sum(ideal) == sum(state), "real reference did not preserve arbitrary signed mass")
    require(abs(mass_defect) <= 2 * eta, "verified mass-defect bound failed")
    def field(values):
        return {"dtype": "ieee754-binary32-le", "shape": [len(values)],
                "hex": "".join(bits(x) for x in values)}
    trace = {"schema": "hepta.hcsn.step-arithmetic-trace.v1", "active_dimension": n,
             "reference_kind": "declared_exact_rational_coefficients", "time_step": str(h),
             "reference_up": [str(x) for x in up], "reference_down": [str(x) for x in down],
             "reference_reset": [str(x) for x in reset], "input_state_f32": field(state),
             "solved_active_f32": field(v), "output_state_f32": field(observed)}
    trace_digest = hashlib.sha256(json.dumps(trace, sort_keys=True).encode()).hexdigest()
    received = verify_trace_receiver(trace, trace_digest)
    require(F(received["eta_verified"]) == eta and F(received["mass_drift_exact"]) == mass_defect,
            "independent trace-receiver implementation disagrees with dense exact reference")
    return {"half_l1_error": error_norm, "eta_verified": eta, "mass_defect": mass_defect,
            "rho_l1": l1(rho), "q_p_l1": l1(q_p), "q_0": q_0, "q_1": q_1,
            "slack": eta - error_norm, "residual_only_eta": l1(rho) / 2,
            "observed_bits_le": [bits(x) for x in observed],
            "observed_solve_bits_le": [bits(x) for x in v]}


def compositions(total, width):
    if width == 1:
        yield (total,)
    else:
        for first in range(total + 1):
            for rest in compositions(total - first, width - 1):
                yield (first,) + rest


def rounding_checks():
    edges = [(F(0), F(0)), (F(1) + power2(-24), F(1)),
             (F(1) + 3 * power2(-24), F(1) + power2(-22)),
             (-F(1) - power2(-24), -F(1)),
             (power2(-150), F(0)), (3 * power2(-150), power2(-148)),
             (power2(-126) - power2(-150), power2(-126))]
    for value, expected in edges:
        require(f32(value) == expected, "binary32 tie/subnormal edge failed")
    # These dyadics are exactly binary64 representable, avoiding double rounding.
    fixtures = [F(i, 1 << p) for i in range(-65, 66) for p in (0, 7, 19, 30)]
    for value in fixtures:
        native = struct.unpack("<f", struct.pack("<f", float(value)))[0]
        require(f32(value) == F.from_float(native), "exact scalar rounding disagrees with struct")
    return {"exact_edge_checks": len(edges), "native_pack_fixture_checks": len(fixtures)}


def message_mass_counterexample():
    # Constant coefficient has zero oscillation, but detects a mass discrepancy.
    c = [F(7), F(7), F(7)]
    y = [F(1), F(0), F(0)]
    x = [F(1) + power2(-23), F(0), F(0)]
    z = [a - b for a, b in zip(x, y)]
    e, m = l1(z) / 2, sum(z)
    oscillation = max(c) - min(c)
    center = (max(c) + min(c)) / 2
    actual = abs(sum(a * b for a, b in zip(c, z)))
    omitted = oscillation * e
    corrected = omitted + abs(center) * abs(m)
    require(actual > omitted and actual == corrected, "mass-term negative control failed")
    return {"coefficient": c, "x": x, "y": y, "actual_message_error": actual,
            "invalid_zero_mass_bound": omitted, "corrected_bound": corrected,
            "counterexample_verified": True}


def reset_rounding_counterexample():
    up = [F(0)] * 3
    down = [F(0)] * 3
    reset = [F(1, 4), F(1, 2), F(1, 4)]
    state = [F(1, 2), F(0), F(0), power2(-25), F(1, 2) - power2(-25)]
    v, observed, _ = step_f32(up, down, F(1, 4), reset, state)
    receipt = certify(up, down, F(1, 4), reset, state, v, observed)
    require(sum(state) == 1 and min(state) >= 0, "negative control not in simplex")
    require(receipt["rho_l1"] == 0 and receipt["half_l1_error"] > 0,
            "reset rounding negative control failed")
    require(receipt["mass_defect"] != 0, "reset rounding mass drift was not exposed")
    return {"state": state, "receipt": receipt, "counterexample_verified": True,
            "invalid_claim": "An exact active solve alone certifies the complete rounded step"}


def fault_counterexamples():
    # Intentional fault injection validates rejection boundaries, not observed
    # faults in the pinned production implementation.
    up = [F(0)]
    down = [F(0)]
    state = [F(1, 2), F(1, 4), F(1, 4)]
    v, observed, _ = step_f32(up, down, F(1, 4), [F(1)], state)
    result = {}
    for label, index in [("age_shift", 1), ("escape_event", 2)]:
        corrupt = list(observed)
        corrupt[index] += power2(-20)
        receipt = certify(up, down, F(1, 4), [F(1)], state, v, corrupt)
        require(receipt["residual_only_eta"] == 0 and receipt["half_l1_error"] > 0,
                "fault injection was not detected by the full contract")
        result[label] = {"fault_injected": True, "receipt": receipt}
    return result


def rate_identity_counterexample():
    # The emulator solves the observed zero-rate transition exactly. Calling that
    # a receipt for a nonzero reference rate silently changes the target map.
    state = [F(1), F(0), F(0)]
    h, reset = F(1, 4), [F(1)]
    v, observed, _ = step_f32([F(0)], [F(0)], h, reset, state)
    wrong = certify([F(0)], [F(0)], h, reset, state, v, observed)
    correct = certify([F(0)], [F(1)], h, reset, state, v, observed)
    require(wrong["eta_verified"] == 0 and correct["half_l1_error"] == F(1, 5),
            "reference-rate mismatch counterexample failed")
    return {"observed_rate": F(0), "intended_reference_rate": F(1),
            "wrong_reference_receipt": wrong, "intended_reference_receipt": correct,
            "counterexample_verified": True}


def finite_message_inequalities():
    # Exhaustive declared finite grid, not a universal theorem by enumeration.
    n = 0
    coefficients = list(itertools.product([F(-2), F(0), F(3)], repeat=3))
    signed_errors = list(itertools.product([F(-1, 4), F(0), F(1, 2)], repeat=3))
    exact_tight = 0
    for c, z in itertools.product(coefficients, signed_errors):
        osc = max(c) - min(c)
        mid = (max(c) + min(c)) / 2
        actual = abs(sum(a * b for a, b in zip(c, z)))
        bound = osc * l1(z) / 2 + abs(mid) * abs(sum(z))
        require(actual <= bound, "mass-aware message inequality failed")
        n += 1
        exact_tight += int(actual == bound)
    return {"cases": n, "exactly_tight_cases": exact_tight}


def run(table_path):
    table_bytes = table_path.read_bytes()
    require(hashlib.sha256(table_bytes).hexdigest() == EXPECTED_SHA256, "pinned TABLES hash mismatch")
    document = json.loads(table_bytes)
    pinned_dt = decode_f32(document["physical"]["dt"], [])[0]
    h_values = [F(1, 64), F(1, 4), pinned_dt]
    rates = [([0, 0, 0], [0, 0, 0]), ([1, 1, 0], [1, 1, 1]),
             ([F(3, 2), F(7, 4), 0], [F(1, 4), F(9, 8), F(5, 2)]),
             ([power2(-12), power2(10), 0], [power2(5), power2(-8), power2(-4)]),
             ([power2(10), power2(-12), 0], [power2(-9), power2(8), power2(11)]),
             ([0, F(3, 4), 0], [2, 0, F(1, 8)]),
             ([F(1, 2), 0, 0], [0, F(1, 4), 0]),
             ([F(15, 4), F(17, 8), 0], [F(7, 8), F(19, 16), F(21, 32)])]
    rates = [([F(v) for v in up], [F(v) for v in down]) for up, down in rates]
    simplex_states = [[F(v, 4) for v in row] for row in compositions(4, 5)]
    extra_states = [[F(-1, 4), F(1, 2), F(1, 4), F(1, 2), F(0)],
                    [F(2), F(-1), F(0), F(0), F(0)],
                    [F(-1, 2), F(-1, 4), F(-1, 4), F(0), F(0)],
                    [F(16), F(-16), power2(-20), F(1, 2), F(1, 4)],
                    [1 + power2(-22), F(0), F(0), F(0), F(0)],
                    [F(1, 2), F(1, 4), F(0), F(1, 8), F(1, 8) + power2(-23)],
                    [F(1, 2), F(0), F(0), power2(-25), F(1, 2) - power2(-25)]]
    reset = [F(1, 4), F(1, 2), F(1, 4)]
    records = []
    residual_only_violations = []
    nonzero_mass_defect_count = 0
    for rate_id, (up, down) in enumerate(rates):
        for h_id, h in enumerate(h_values):
            reference = reference_operator(up, down, h)
            for state_id, state in enumerate(simplex_states + extra_states):
                v, observed, pivot = step_f32(up, down, h, reset, state)
                receipt = certify(up, down, h, reset, state, v, observed, reference)
                receipt.update({"case": [rate_id, h_id, state_id], "minimum_observed_pivot": pivot})
                records.append(receipt)
                nonzero_mass_defect_count += int(receipt["mass_defect"] != 0)
                if receipt["half_l1_error"] > receipt["residual_only_eta"]:
                    residual_only_violations.append(receipt)
    max_error = max(records, key=lambda x: x["half_l1_error"])
    max_eta = max(records, key=lambda x: x["eta_verified"])
    require(residual_only_violations, "expected incomplete-contract counterexample absent")
    serial = json.dumps(exact_strings(records), sort_keys=True, separators=(",", ":")).encode()
    return exact_strings({
        "schema": "hepta.hcsn.exact-rational-error-contract-checks.v1",
        "table_sha256": EXPECTED_SHA256,
        "pinned_dt_exact": pinned_dt,
        "reference": "real transition using declared exact rational rate fixtures; not continuous Bernoulli rates",
        "arithmetic": "exact Fraction reference and explicit IEEE binary32 round-to-nearest ties-to-even emulator",
        "rounding_checks": rounding_checks(),
        "enumeration": {"rate_fixtures": len(rates), "time_steps": len(h_values),
                        "simplex_grid_states": len(simplex_states), "additional_states": len(extra_states),
                        "certified_step_cases": len(records), "failures": 0,
                        "standalone_trace_receiver_checked_for_every_case": True,
                        "nonzero_mass_defect_cases": nonzero_mass_defect_count,
                        "incomplete_residual_only_bound_violations": len(residual_only_violations),
                        "full_case_record_sha256": hashlib.sha256(serial).hexdigest()},
        "fixtures": {"rates": rates, "time_steps": h_values, "reset": reset,
                     "simplex_grid": "all nonnegative 5-vectors of denominator 4 and exact sum 1",
                     "additional_states": extra_states},
        "maximum_observed_half_l1_error": max_error,
        "maximum_verified_eta": max_eta,
        "first_incomplete_contract_counterexample": residual_only_violations[0],
        "message_inequalities": finite_message_inequalities(),
        "negative_controls": {
            "missing_mass_term": message_mass_counterexample(),
            "missing_reset_rounding": reset_rounding_counterexample(),
            "missing_shift_or_event_terms": fault_counterexamples(),
            "unbound_reference_rates": rate_identity_counterexample()},
        "verified": True,
        "universal_proof_by_enumeration_claimed": False,
        "native_hcsn_forward_calls": 0, "network_forward_calls": 0,
        "fits": 0, "new_task_samples": 0,
        "uncertified": ["native compiler/library equivalence", "Bernoulli/expm1/tanh evaluation",
                        "full raw-input drive error nu", "task utility", "long-run contraction"]})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("tables", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.tables), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
