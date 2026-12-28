"""Independent checks of the R16 public numerical-reference API."""
from fractions import Fraction
import argparse
import importlib.util
import json
from pathlib import Path
import random
import sys

import numpy as np

def solve_exact(gram, rhs):
    d, c = len(gram), len(rhs[0])
    augmented = [list(map(Fraction, gram[i] + rhs[i])) for i in range(d)]
    for k in range(d):
        pivot = next(i for i in range(k, d) if augmented[i][k])
        augmented[k], augmented[pivot] = augmented[pivot], augmented[k]
        value = augmented[k][k]
        augmented[k] = [v / value for v in augmented[k]]
        for i in range(d):
            if i != k:
                value = augmented[i][k]
                augmented[i] = [v - value * w for v, w in zip(augmented[i], augmented[k])]
    return [row[d:d + c] for row in augmented]


def round_away(value):
    sign = -1 if value < 0 else 1
    q, r = divmod(abs(value.numerator), value.denominator)
    return sign * (q + int(2 * r >= value.denominator))





def exact_state(rows, labels, d, c, ridge):
    gram = [[ridge * int(i == k) + sum(row[i] * row[k] for row in rows)
             for k in range(d)] for i in range(d)]
    rhs = [[sum(row[i] * int(label == j) for row, label in zip(rows, labels))
            for j in range(c)] for i in range(d)]
    return gram, rhs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--module', type=Path, default=Path(__file__).with_name('residual_guard.py'))
    parser.add_argument('--output', type=Path, default=Path(__file__).with_name('test_residual_guard_results.json'))
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location('r16_reviewed', args.module)
    R16 = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = R16
    spec.loader.exec_module(R16)
    rng = random.Random(92616)
    accepted = rejected = checked = 0
    zero_rhs = 0
    for trial in range(100):
        d, c, ridge = 4, 3, rng.choice([1, 3, 16])
        n = rng.randrange(1, 25)
        rows = [[rng.randrange(2) for _ in range(d - 1)] + [1] for _ in range(n)]
        labels = [rng.randrange(c) for _ in rows]
        state = R16.IntegerRidgeState(d, c, ridge)
        state.add(range(n), np.asarray(rows, dtype=np.uint8), np.asarray(labels))
        # Audit a nonempty state, a partial withdrawal, then complete withdrawal.
        alive = list(range(n))
        for phase in range(3):
            gram, rhs = exact_state([rows[i] for i in alive], [labels[i] for i in alive], d, c, ridge)
            actual_g, actual_t = state.moments()
            assert actual_g.tolist() == gram and actual_t.tolist() == rhs
            exact = solve_exact(gram, rhs)
            ideal = np.asarray([[float(v) for v in row] for row in exact], dtype=np.float64)
            candidates = [ideal, np.nextafter(ideal, np.inf), np.zeros_like(ideal), ideal + 1e-6]
            queries = [[rng.randrange(2) for _ in range(d - 1)] + [1] for _ in range(5)] + [[0] * d]
            references = [max(range(c), key=lambda j: sum(Fraction(x[i]) * exact[i][j] for i in range(d)))
                          for x in queries]
            for candidate in candidates:
                for profile in ['binary64_exact', 'q24_exact']:
                    witness = state.witness(candidate, profile)
                    assert witness.version == state.version
                    results = witness.decide(np.asarray(queries, dtype=np.uint8))
                    q, denominator = witness.numerators.tolist(), witness.denominator
                    expected_residual = [[sum(gram[i][k] * q[k][j] for k in range(d))
                                          - denominator * rhs[i][j] for j in range(c)] for i in range(d)]
                    assert witness.residual.tolist() == expected_residual
                    for decision, reference in zip(results, references):
                        checked += 1
                        if decision.action is None:
                            rejected += 1
                        else:
                            accepted += 1
                            assert decision.action == reference, (trial, phase, profile, decision, reference)
                            zero_rhs += int(decision.reason == 'zero_rhs_exact_solution')
            if phase == 0:
                removed = alive[:len(alive) // 2]
                if removed:
                    state.remove(removed)
                    alive = alive[len(alive) // 2:]
            elif phase == 1:
                state.remove(alive)
                alive = []

    # Dtype regression: true count 600 exceeds the uint8 arithmetic range.
    state = R16.IntegerRidgeState(3, 3, 16)
    state.add(range(600), np.ones((600, 3), dtype=np.uint8), np.ones(600, dtype=np.uint8))
    gram, rhs = state.moments()
    assert np.array_equal(gram, np.full((3, 3), 600) + 16 * np.eye(3, dtype=np.int64))
    assert rhs[:, 1].tolist() == [600, 600, 600]
    state.remove(range(600))
    assert np.array_equal(state.moments()[0], 16 * np.eye(3, dtype=np.int64))

    # Q24 half cases, exact float neighbors and magnitudes at the cap.
    values = np.asarray([[0.5 / 2**24, -0.5 / 2**24, 1.5 / 2**24, -1.5 / 2**24,
                          np.nextafter(0.5 / 2**24, 0.0), np.nextafter(-0.5 / 2**24, 0.0), 8., -8.]],
                        dtype=np.float64)
    q, denominator = R16.transcribe_weights(values, 'q24_exact')
    expected = [round_away(Fraction.from_float(float(v)) * 2**24) for v in values.flat]
    assert q.ravel().tolist() == expected and denominator == 2**24


    extremes = np.asarray([[np.nextafter(0., 1.), np.finfo(np.float64).max, -0.]], dtype=np.float64)
    q, denominator = R16.transcribe_weights(extremes, 'binary64_exact')
    assert all(Fraction(int(v), denominator) == Fraction.from_float(float(w))
               for v, w in zip(q.flat, extremes.flat))
    for invalid in [float('nan'), float('inf'), -float('inf')]:
        try:
            R16.transcribe_weights(np.asarray([[invalid]], dtype=np.float64), 'binary64_exact')
        except ValueError:
            pass
        else:
            raise AssertionError('nonfinite candidate accepted')
    threshold = R16.IntegerRidgeState(1, 2, 1)
    threshold.add([0], np.asarray([[1]], dtype=np.uint8), np.asarray([0]))
    # m=1, ||x||=1, ||r||=1, lambda=1: equality must refuse strict dominance.
    decision = threshold.witness(np.asarray([[1., 0.]], dtype=np.float64)).decide(np.asarray([[1]], dtype=np.uint8))[0]
    assert decision.action is None

    # Verify limb arithmetic against a fully independent Python-int triple sum.
    products = 0
    for bits in [64, 128, 512, 1074, 2100]:
        a = np.asarray([[rng.randrange(-2_000_000, 2_000_001) for _ in range(7)] for _ in range(4)], dtype=np.int64)
        b = np.asarray([[rng.randrange(-(1 << bits), 1 << bits) for _ in range(3)] for _ in range(7)], dtype=object)
        expected = [[sum(int(a[i, k]) * int(b[k, j]) for k in range(7)) for j in range(3)] for i in range(4)]
        assert R16._integer_product(a, b).tolist() == expected
        products += 1
    result = {'seed': 92616, 'systems': 100, 'candidate_decisions': checked,
              'accepted': accepted, 'refused': rejected, 'false_certificates': 0,
              'exact_zero_rhs_decisions': zero_rhs, 'withdrawal_phases_per_system': 3,
              'uint8_count600_passed': True, 'q24_half_cases_passed': True,
              'big_integer_product_cases_passed': products,
              'dyadic_extremes_passed': True, 'nonfinite_rejection_passed': True,
              'strict_squared_boundary_refused': True,
              'scope': 'independent numerical API review, no model or consensus validation'}
    output = args.output
    output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
