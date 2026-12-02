"""Exact arithmetic controls, not a native execution or learning benchmark."""

from fractions import Fraction as F
from itertools import product
import json
from math import gcd
from time import perf_counter_ns


def trunc_div(value, scale):
    return value // scale if value >= 0 else -((-value) // scale)


def ratio(value):
    return {"numerator": value.numerator, "denominator": value.denominator}


def check_remainders_and_loss():
    count = 0
    for q in (2, 4, 8):
        for lattice in (g for g in range(1, q + 1) if q % g == 0):
            epsilon = F(q - lattice, q * q)
            for accumulator in range(-8 * q * q - q + 1, 8 * q * q + q):
                if accumulator % lattice:
                    continue
                affine = F(accumulator, q * q)
                native = F(trunc_div(accumulator, q), q)
                assert abs(native) <= 8
                assert abs(affine - native) <= epsilon
                for target in (0, 1):
                    delta = (affine - target) ** 2 - (native - target) ** 2
                    assert abs(delta) <= (16 + 2 * target) * epsilon + epsilon**2
                    count += 1
    return {"pass": True, "scalar_checks": count, "scales": [2, 4, 8]}


def check_finite_comparator():
    q, k, xraw = 4, 2, 1
    regularizer = F(1, q)
    epsilon = F(q - gcd(q, xraw), q * q)
    allowance = (16 * k + 2) * epsilon + k * epsilon**2
    # The affine comparator can use a bias. The finite Q-parameter comparator
    # below restricts it to zero; its minimum can only be higher.
    affine_minimum = regularizer / (regularizer + 1 + F(xraw, q) ** 2)
    candidates = []
    for weights in product(range(-8 * q, 8 * q + 1), repeat=k):
        accumulators = [w * xraw for w in weights]
        native = [F(trunc_div(a, q), q) for a in accumulators]
        if any(abs(value) > 8 for value in native):
            continue
        affine = [F(a, q * q) for a in accumulators]
        prior = regularizer * sum(F(w, q) ** 2 for w in weights)
        native_loss = sum((value - target) ** 2 for value, target in zip(native, (0, 1)))
        affine_loss = sum((value - target) ** 2 for value, target in zip(affine, (0, 1)))
        candidates.append((native_loss + prior, affine_loss + prior, native_loss - affine_loss))
    native_minimum = min(c[0] for c in candidates)
    for native, affine, candidate_delta in candidates:
        exact_affine_gap = affine - affine_minimum
        assert native - native_minimum <= exact_affine_gap + max(0, candidate_delta) + allowance
    return {"pass": True, "finite_candidates": len(candidates),
            "native_minimum": ratio(native_minimum),
            "unconstrained_affine_minimum": ratio(affine_minimum),
            "comparator_allowance": ratio(allowance)}


def check_q24_tie_and_lattice():
    q = 1 << 24
    accumulators = [-1, 1]
    native = [trunc_div(value, q) for value in accumulators]
    assert native == [0, 0]
    assert max(range(2), key=accumulators.__getitem__) == 1
    assert max(range(2), key=native.__getitem__) == 0
    for weights in ((-3, 7), (q - 1, -q + 1), (8 * q, -8 * q)):
        for features in ((q, -q), (2 * q, 3 * q), (0, 0)):
            accumulator = sum(w * x for w, x in zip(weights, features))
            assert accumulator % q == 0
    return {"pass": True, "q": q, "native_tie_scores_q24": native,
            "affine_winner": 1, "native_first_max_winner": 0,
            "integer_feature_remainder": 0}


if __name__ == "__main__":
    started = perf_counter_ns()
    controls = {"remainder_and_loss": check_remainders_and_loss(),
                "finite_comparator": check_finite_comparator(),
                "q24_tie_and_lattice": check_q24_tie_and_lattice()}
    print(json.dumps({"profile": "exact-q24-native-gap-derivation-control-v1",
                      "base_source_commit": "64b790b87e799adfa184652a9a32020ff10b4a1d",
                      "controls": controls, "elapsed_nanos": perf_counter_ns() - started,
                      "native_rust_qualification": "PENDING",
                      "model_training_jobs": 0, "remote_encoder_calls": 0}, indent=2))
