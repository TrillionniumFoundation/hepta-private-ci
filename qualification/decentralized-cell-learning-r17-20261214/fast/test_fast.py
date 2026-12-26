"""Independent rounding/product checks and exact-reference decision comparisons."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import random
import sys

import numpy as np

import fast_guard as fast
import residual_guard as reference
from references import import_checked


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def independent_round(value):
    scaled = Fraction.from_float(float(value)) * (1 << 24)
    whole, remainder = divmod(abs(scaled.numerator), scaled.denominator)
    rounded = whole + int(2 * remainder >= scaled.denominator)
    return -rounded if scaled < 0 else rounded


def check_quantizer():
    rng = np.random.default_rng(17016)
    samples = list(rng.integers(0, 2**64, size=12000, dtype=np.uint64).view(np.float64))
    samples += [0., -0., np.nextafter(0., 1.), -np.nextafter(0., 1.), 8., -8.]
    for exponent in range(-1074, 5):
        v = np.ldexp(1., exponent)
        for candidate in (np.nextafter(v, 0.), v, np.nextafter(v, np.inf)):
            samples += [candidate, -candidate]
    for numerator in [0, 1, 2, 3, 7, 127, 1023, 2**27 - 1, 2**27]:
        midpoint = (numerator + .5) / 2**24
        for value in [np.nextafter(midpoint, 0.), midpoint, np.nextafter(midpoint, np.inf)]:
            samples += [value, -value]
    accepted, refused = [], []
    for value in samples:
        if not np.isfinite(value):
            refused.append(value)
        else:
            target = independent_round(value)
            if abs(target) > 8 * fast.Q24:
                refused.append(value)
            else:
                accepted.append((value, target))
    values = np.asarray([value for value, _ in accepted], dtype=np.float64).reshape(1, -1)
    result, denominator = fast.transcribe_weights(values, "q24_exact")
    require(result.ravel().tolist() == [target for _, target in accepted], "Fraction quantization mismatch")
    require(denominator == 2**24, "wrong Q24 denominator")
    for value in refused:
        try:
            fast.transcribe_weights(np.asarray([[value]], dtype=np.float64), "q24_exact")
        except ValueError:
            continue
        raise AssertionError("out-of-profile coefficient accepted")
    require(np.array_equal(fast.transcribe_weights(values.T, "q24_exact")[0], result.T),
            "strided quantization differs")
    return dict(sampled=len(samples), accepted=len(accepted), rejected=len(refused),
                source_bit_patterns_sha256=hashlib.sha256(np.asarray(samples, dtype=np.float64).tobytes()).hexdigest())


def check_products_and_predicates():
    rng = random.Random(17017)
    products = 0
    for limit in [0, 1, 2**20, 2**26, 2**30, 2**40, 2**62]:
        a = np.asarray([[rng.randint(-limit, limit) for _ in range(7)] for _ in range(4)], dtype=np.int64)
        b = np.asarray([[rng.randint(-limit, limit) for _ in range(3)] for _ in range(7)], dtype=np.int64)
        expected = [[sum(int(a[i, k]) * int(b[k, j]) for k in range(7)) for j in range(3)] for i in range(4)]
        for conditional in [False, True]:
            require(fast._exact_product(a, b, conditional).tolist() == expected, "exact product mismatch")
            products += 1
    for boundary in [2**53 - 1, 2**53, 2**53 + 1, 2**63 - 1]:
        for conditional in [False, True]:
            actual = fast._exact_product(np.asarray([[1]], dtype=np.int64),
                                         np.asarray([[boundary]], dtype=np.int64), conditional)
            require(actual.tolist() == [[boundary]], "product bound endpoint mismatch")
            products += 1
    compared = 0
    for cls in [fast.IntegerRidgeState, fast.ExactBlasIntegerRidgeState]:
        for n, d, c, ridge in [(2, 1, 2, 1), (600, 128, 5, 1), (600, 128, 5, 1000000), (1, 4, 3, 16)]:
            rows = np.asarray([[rng.randrange(2) for _ in range(d)] for _ in range(n)], dtype=np.uint8)
            labels = np.asarray([rng.randrange(c) for _ in range(n)])
            old, new = reference.IntegerRidgeState(d, c, ridge), cls(d, c, ridge)
            for state in [old, new]:
                state.add(range(n), rows, labels)
            queries = np.asarray([[rng.randrange(2) for _ in range(d)] for _ in range(20)]
                                 + [[0] * d, [1] * d], dtype=np.uint8)
            for level in [0., 2**-24, .5, 8.]:
                candidate = np.asarray([[rng.choice([-level, level]) for _ in range(c)] for _ in range(d)], dtype=np.float64)
                a, b = old.witness(candidate, "q24_exact"), new.witness(candidate, "q24_exact")
                require(a.residual.tolist() == b.residual.tolist(), "residual mismatch")
                require(a.scores(queries).tolist() == b.scores(queries).tolist(), "scores mismatch")
                require(a.decide(queries) == b.decide(queries), "bounded predicate differs from reference")
                original_scores = b.scores(queries).copy()
                b.numerators[:] = 0
                b.residual[:] = 0
                require(np.array_equal(b.scores(queries), original_scores), "mutable witness alias")
                compared += len(queries)
            state_before = new.witness(np.zeros((d, c)), "q24_exact")
            new.remove(range(n))
            require(state_before.version < new.version, "snapshot version did not remain fixed")
    return dict(integer_products=products, reference_decisions=compared)


def validate(directory, inherited):
    if not __debug__:
        raise RuntimeError("verification must not run under Python -O")
    directory, inherited = Path(directory), Path(inherited)
    directory.mkdir(parents=True, exist_ok=True)
    pinned = import_checked("r17_pinned_fraction_test", inherited / "test_residual_guard.py")
    argv = list(sys.argv)
    results = {}
    try:
        for name in ["fast_guard", "fast_blas"]:
            output = directory / (name + "_fraction.json")
            sys.argv = ["pinned_fraction", "--module", str(Path(__file__).with_name(name + ".py")),
                        "--output", str(output)]
            pinned.main()
            results[name] = json.loads(output.read_text())
    finally:
        sys.argv = argv
    fast.COUNTERS.clear()
    results["quantizer"] = check_quantizer()
    results["range_checks"] = check_products_and_predicates()
    results["exercised_branches"] = dict(fast.COUNTERS)
    require(fast.COUNTERS["python_product_fallbacks"] > 0, "Python product branch unexercised")
    require(fast.COUNTERS["python_norm_columns"] > 0, "Python square branch unexercised")
    require(fast.COUNTERS["python_decision_rows"] > 0, "Python predicate branch unexercised")
    (directory / "unit_results.json").write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")
    return results


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    print(json.dumps(validate(here / "local_checks", here / "inherited"), indent=2))
