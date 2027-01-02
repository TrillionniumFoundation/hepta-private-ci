"""Exact finite checks for Cell growth with a fixed old coordinate metric."""

import argparse
import datetime
from fractions import Fraction as Q
import gzip
import hashlib
import json
from pathlib import Path
import platform
import random
import time


def norm(x, weights):
    return max(abs(a) / w for a, w in zip(x, weights, strict=True))


def subtract(x, y):
    return [a - b for a, b in zip(x, y, strict=True)]


def matvec(matrix, x):
    return [sum(a * b for a, b in zip(row, x, strict=True)) for row in matrix]


def apply(matrix, bias, x):
    return [a + b for a, b in zip(matvec(matrix, x), bias, strict=True)]


def fixed_point(matrix, bias):
    n = len(bias)
    rows = [[Q(i == j) - matrix[i][j] for j in range(n)] + [bias[i]]
            for i in range(n)]
    for j in range(n):
        pivot = next(i for i in range(j, n) if rows[i][j])
        rows[j], rows[pivot] = rows[pivot], rows[j]
        scale = rows[j][j]
        rows[j] = [a / scale for a in rows[j]]
        for i in range(n):
            if i != j:
                factor = rows[i][j]
                rows[i] = [a - factor * b for a, b in zip(rows[i], rows[j], strict=True)]
    result = [row[-1] for row in rows]
    assert apply(matrix, bias, result) == result
    return result


def admission(matrix, outgoing, incoming, self_gain, weights, q):
    n = len(weights)
    assert n > 0 and len(matrix) == n and len(outgoing) == len(incoming) == n
    assert all(len(row) == n for row in matrix)
    assert all(a >= 0 for row in matrix for a in row)
    assert all(a >= 0 for a in outgoing + incoming) and self_gain >= 0
    assert all(w > 0 for w in weights) and 0 < q < 1 and self_gain < q
    slack = [q * w - a for w, a in zip(weights, matvec(matrix, weights), strict=True)]
    assert all(s >= 0 for s in slack)
    lower = sum(c * w for c, w in zip(incoming, weights, strict=True)) / (q - self_gain)
    upper_values = [s / b for s, b in zip(slack, outgoing, strict=True) if b > 0]
    upper = min(upper_values) if upper_values else None
    accepted = upper is None or (upper > 0 and lower <= upper)
    new_weight = None
    if accepted:
        new_weight = max(lower, Q(1)) if upper is None else (lower + upper) / 2
        assert new_weight > 0 and new_weight >= lower
        assert upper is None or new_weight <= upper
    return {"accepted": accepted, "slack": slack, "lower": lower,
            "upper": upper, "new_weight": new_weight}


def trial(seed, steps=24):
    rng = random.Random(seed)
    n = 2 + seed % 4
    weights = [Q(1 + (i + seed) % 3) for i in range(n)]
    q = (Q(1, 2), Q(2, 3), Q(3, 4))[seed % 3]
    old_q = q / 2
    self_gain = q / (2 + seed % 2)
    provisional_v = Q(1 + seed % 5, 2)
    gain = []
    for i in range(n):
        counts = [rng.randint(1, 4) for _ in range(n)]
        gain.append([old_q * Q(k, sum(counts)) * weights[i] / weights[j]
                     for j, k in enumerate(counts)])
    slack = [q * w - a for w, a in zip(weights, matvec(gain, weights), strict=True)]
    outgoing = [s * Q(rng.randint(1, 3), 4) / provisional_v for s in slack]
    counts = [rng.randint(1, 4) for _ in range(n)]
    fraction = Q(rng.randint(1, 3), 4)
    incoming = [(q - self_gain) * provisional_v * fraction * Q(k, sum(counts)) / w
                for k, w in zip(counts, weights, strict=True)]
    allowed = admission(gain, outgoing, incoming, self_gain, weights, q)
    assert allowed["accepted"]
    v = allowed["new_weight"]
    extended_weights = weights + [v]
    gain_extended = [row + [b] for row, b in zip(gain, outgoing, strict=True)]
    gain_extended.append(incoming + [self_gain])
    row_sums = [a / w for a, w in zip(matvec(gain_extended, extended_weights), extended_weights, strict=True)]
    assert all(a <= q for a in row_sums)
    bad_outgoing = outgoing[:]
    assert allowed["lower"] > 0 and slack[0] > 0
    bad_outgoing[0] = 2 * slack[0] / allowed["lower"]
    refused = admission(gain, bad_outgoing, incoming, self_gain, weights, q)
    assert not refused["accepted"] and refused["upper"] < refused["lower"]

    matrix = [[a * rng.choice((-1, 1)) for a in row] for row in gain_extended]
    old_matrix = [row[:n] for row in matrix[:n]]
    bias = [(1 - q) * w * Q(rng.randint(-2, 2), 8) for w in extended_weights]
    radius = Q(4)
    for i in range(n + 1):
        assert sum(abs(a) * radius * w for a, w in zip(matrix[i], extended_weights, strict=True)) + abs(bias[i]) <= radius * extended_weights[i]
    old_fixed = fixed_point(old_matrix, bias[:n])
    new_fixed = fixed_point(matrix, bias)
    lifted_old = old_fixed + [Q(0)]
    residual = norm(subtract(apply(matrix, bias, lifted_old), lifted_old), extended_weights)
    displacement = norm(subtract(new_fixed, lifted_old), extended_weights)
    assert displacement <= residual / (1 - q)
    assert norm(old_fixed, weights) <= radius and norm(new_fixed, extended_weights) <= radius
    state = [w * Q(rng.randint(-8, 8), 4) for w in extended_weights]
    initial_error = norm(subtract(state, new_fixed), extended_weights)
    trace = [{"step": 0, "state": state, "error": initial_error, "bound": initial_error}]
    for t in range(1, steps + 1):
        state = apply(matrix, bias, state)
        error = norm(subtract(state, new_fixed), extended_weights)
        bound = q ** t * initial_error
        assert error <= bound and norm(state, extended_weights) <= radius
        trace.append({"step": t, "state": state, "error": error, "bound": bound})
    return {"seed": seed, "old_dimension": n, "q": q, "old_q": old_q,
            "weights": weights, "gain": gain, "outgoing": outgoing,
            "incoming": incoming, "self_gain": self_gain, "admission": allowed,
            "overspend_refusal": refused, "overspend_outgoing": bad_outgoing,
            "extended_weights": extended_weights, "row_sums": row_sums,
            "matrix": matrix, "bias": bias, "radius": radius,
            "old_fixed": old_fixed, "new_fixed": new_fixed,
            "activation_residual": residual, "fixed_point_displacement": displacement,
            "fixed_point_bound": residual / (1 - q), "trace": trace}


def reserve(ledger, request_id, expected_revision, amount):
    """Finite reference state machine; no distributed authority is implied."""
    payload = {"expected_revision": expected_revision, "amount": amount}
    if request_id in ledger["applied"]:
        return "replay" if ledger["applied"][request_id] == payload else "content_conflict"
    if expected_revision != ledger["revision"]:
        return "stale_revision"
    if amount < 0 or amount > ledger["remaining"]:
        return "insufficient_budget"
    ledger["remaining"] -= amount
    ledger["revision"] += 1
    ledger["applied"][request_id] = payload
    return "applied"


def counterexamples_and_reservations():
    runaway = [[Q(1, 2), Q(1)], [Q(1), Q(1, 2)]]
    admission_runaway = admission([[Q(1, 2)]], [Q(1)], [Q(1)], Q(1, 2), [Q(1)], Q(3, 4))
    assert not admission_runaway["accepted"]
    state = [Q(1), Q(1)]
    runaway_trace = [state]
    for t in range(1, 17):
        state = matvec(runaway, state)
        assert state == [Q(3, 2) ** t] * 2
        runaway_trace.append(state)
    individually = admission([[Q(1, 4)]], [Q(1, 2)], [Q(3, 4)], Q(0), [Q(1)], Q(3, 4))
    assert individually["accepted"] and individually["new_weight"] == 1
    combined = [[Q(1, 4), Q(1, 2), Q(1, 2)],
                [Q(3, 4), Q(0), Q(0)], [Q(3, 4), Q(0), Q(0)]]
    unchanged = [Q(1), Q(3, 4), Q(3, 4)]
    assert matvec(combined, unchanged) == unchanged
    zero = admission([[Q(3, 4)]], [Q(1)], [Q(0)], Q(0), [Q(1)], Q(3, 4))
    assert zero["lower"] == zero["upper"] == 0 and not zero["accepted"]
    empty_outgoing = admission([[Q(1, 4)]], [Q(0)], [Q(0)], Q(0), [Q(1)], Q(3, 4))
    assert empty_outgoing["upper"] is None and empty_outgoing["new_weight"] > 0
    def domain_contains(point):
        return -1 <= point[0] <= 1 and 1 <= point[1] <= 2
    def domain_counter_map(point):
        if domain_contains(point):
            return [Q(0), Q(2)]
        assert point == [Q(0), Q(0)]
        return point[:]
    invalid_reference = [Q(0), Q(0)]
    legal_fixed = [Q(0), Q(2)]
    assert not domain_contains(invalid_reference) and domain_contains(legal_fixed)
    assert domain_counter_map(legal_fixed) == legal_fixed
    invalid_residual = norm(subtract(domain_counter_map(invalid_reference), invalid_reference), [Q(1), Q(1)])
    invalid_displacement = norm(subtract(legal_fixed, invalid_reference), [Q(1), Q(1)])
    assert invalid_residual == 0 and invalid_displacement == 2
    assert invalid_displacement > invalid_residual / (1 - Q(1, 2))
    histories = []
    for first, second in [("cell_a", "cell_b"), ("cell_b", "cell_a")]:
        ledger = {"revision": 0, "remaining": Q(1, 2), "applied": {}}
        outcomes = []
        operations = [(first, 0, Q(1, 2), "applied"),
                      (second, 0, Q(1, 2), "stale_revision"),
                      (first, 0, Q(1, 2), "replay"),
                      (first, 0, Q(1, 4), "content_conflict"),
                      (first, 1, Q(1, 2), "content_conflict"),
                      (second, 1, Q(1, 2), "insufficient_budget")]
        for request_id, revision, amount, expected in operations:
            actual = reserve(ledger, request_id, revision, amount)
            assert actual == expected
            assert sum(p["amount"] for p in ledger["applied"].values()) + ledger["remaining"] == Q(1, 2)
            assert ledger["remaining"] >= 0
            outcomes.append({"request": request_id, "expected_revision": revision,
                             "amount": amount, "outcome": actual,
                             "revision_after": ledger["revision"], "remaining_after": ledger["remaining"]})
        histories.append(outcomes)
    return {"runaway": {"gain": runaway, "refusal": admission_runaway, "trace": runaway_trace},
            "concurrent_reuse": {"individual": individually, "combined": combined,
                                 "nonzero_fixed_point": unchanged},
            "zero_weight_refusal": zero, "empty_outgoing_positive_weight": empty_outgoing,
            "outside_domain_reference": {"reference": invalid_reference, "fixed_point": legal_fixed,
                                         "invalid_residual": invalid_residual,
                                         "displacement": invalid_displacement},
            "reservation_histories": histories}


def encode(value):
    if isinstance(value, Q):
        return [value.numerator, value.denominator]
    if isinstance(value, list):
        return [encode(item) for item in value]
    if isinstance(value, dict):
        return {str(key): encode(item) for key, item in value.items()}
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=False)
    started_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
    start = time.monotonic()
    source = Path(__file__).read_bytes()
    (out / "source.py").write_bytes(source)
    scenarios = [trial(seed) for seed in range(32)]
    cases = counterexamples_and_reservations()
    doc = {"schema": "hepta.circuit_growth.exact_reference.v1", "scenarios": scenarios,
           "counterexamples_and_reservations": cases}
    raw = json.dumps(encode(doc), sort_keys=True, separators=(",", ":")).encode()
    archive = gzip.compress(raw, mtime=0)
    (out / "exact_trials.json.gz").write_bytes(archive)
    result = {"schema": "hepta.circuit_growth.execution.v1", "exit_code": 0,
              "started_at_utc": started_at, "finished_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "elapsed_seconds": time.monotonic() - start, "python": platform.python_version(),
              "source_sha256": hashlib.sha256(source).hexdigest(), "scenarios": len(scenarios),
              "accepted_growths": len(scenarios), "overspend_refusals": len(scenarios),
              "convergence_checks": sum(len(s["trace"]) - 1 for s in scenarios),
              "fixed_point_displacement_checks": len(scenarios), "counterexample_families": 4,
              "reservation_interleavings": 2, "reservation_operations": 12,
              "canonical_bytes": len(raw), "canonical_sha256": hashlib.sha256(raw).hexdigest(),
              "archive_bytes": len(archive), "archive_sha256": hashlib.sha256(archive).hexdigest(),
              "BP_steps": 0, "model_calls": 0, "production_adoptions": 0}
    (out / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
