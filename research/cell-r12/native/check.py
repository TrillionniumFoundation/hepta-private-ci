"""Independent integer, rational-error, complete-vector and invalid-input checks."""

import itertools
import json
import random
import tempfile
from fractions import Fraction
from pathlib import Path

import numpy as np

from kernels import KERNELS, PACK_BASE, Q, W, clamp, trunc
from native import build


def check(output, admitted=False, shifts=False):
    native, meta = build(output, admitted=admitted, shifts=shifts)
    rng = random.Random(121404)
    counts, max_error_units = {}, Fraction(0)
    for name, (assembly, _, reference) in KERNELS.items():
        ranges = list(assembly.bounds.values())
        counters = {'valid': 0, 'invalid': 0}
        values = itertools.chain(
            itertools.product(*[sorted({a, b, 0}) for a, b in ranges]),
            ([rng.randint(a, b) for a, b in ranges] for _ in range(25_000)))
        for args in values:
            actual = native.functions[name](*args)
            assert actual == reference(*args), (name, args, actual, reference(*args))
            counters['valid'] += 1
            if name == 'update_pair':
                w, e, phi, selected, decay, step = args
                ideal_e = max(Fraction(e * decay, Q), phi if selected else 0)
                ideal_w = clamp(Fraction(w) + step * ideal_e / Q, -W, W)
                actual_w, actual_e = actual // PACK_BASE - W, actual % PACK_BASE
                assert 0 <= ideal_e - actual_e < 1
                error = abs(Fraction(actual_w) - ideal_w)
                assert error < 1 + abs(Fraction(step, Q))
                max_error_units = max(error, max_error_units)
        baseline = [(lo + hi) // 2 for lo, hi in ranges]
        for i, (lo, hi) in enumerate(ranges):
            for bad in (lo - 1, hi + 1, -(1 << 63), (1 << 63) - 1):
                if lo <= bad <= hi:
                    continue
                args = baseline.copy()
                args[i] = bad
                assert native.functions[name](*args) == -1
                counters['invalid'] += 1
            for bad in (1 << 64, 0.5):
                args = baseline.copy()
                args[i] = bad
                try:
                    native.scalar(name, *args)
                except ValueError:
                    counters['invalid'] += 1
                else:
                    raise AssertionError('Python transport narrowed an invalid scalar')
        counts[name] = counters
    rounds = 0
    stream = np.random.default_rng(121414)
    for actions, dim in itertools.product((1, 2, 3), (1, 9, 577)):
        w = stream.integers(-W, W + 1, (actions, dim), dtype=np.int64)
        e = stream.integers(0, Q + 1, (actions, dim), dtype=np.int64)
        for _ in range(32):
            phi = stream.integers(0, Q + 1, dim, dtype=np.int64)
            action, decay, step = rng.randrange(actions), rng.randrange(Q + 1), rng.randint(-5 * Q, 5 * Q)
            expected_e = (e * decay) // Q
            expected_e[action] = np.maximum(expected_e[action], phi)
            product = expected_e * step
            addition = (np.abs(product) // Q) * np.sign(product)
            expected_w = np.clip(w + addition, -W, W)
            native.update(w, e, phi, action, decay, step)
            assert np.array_equal(w, expected_w) and np.array_equal(e, expected_e)
            rounds += 1
        # A late invalid coordinate must leave the entire earlier prefix intact.
        for target, bad in ((w, W + 1), (e, Q + 1), (phi, -1)):
            old = target.copy()
            target.flat[-1] = bad
            before_w, before_e = w.copy(), e.copy()
            try:
                native.update(w, e, phi, action, decay, step)
            except ValueError:
                pass
            else:
                raise AssertionError('out-of-domain vector admitted')
            assert np.array_equal(w, before_w) and np.array_equal(e, before_e)
            target[:] = old
    w = np.zeros((2, 9), dtype=np.int64)
    e = np.zeros_like(w)
    phi = np.ones(9, dtype=np.int64)
    for weights, traces, features in ((w, w, phi), (w, e, w[0]), (w, e, e[0])):
        before = [a.copy() for a in (weights, traces, features)]
        try:
            native.update(weights, traces, features, 0, Q, Q)
        except ValueError:
            pass
        else:
            raise AssertionError('overlapping update storage admitted')
        assert all(np.array_equal(a, b) for a, b in zip((weights, traces, features), before))
    w.flags.writeable = False
    try:
        native.update(w, e, phi, 0, Q, Q)
    except ValueError:
        pass
    else:
        raise AssertionError('read-only state admitted')
    meta.update(checks=counts, vector_rounds=rounds, invalid_vectors=27,
                storage_rejections=4,
                max_weight_error_q20_units=str(max_error_units),
                error_bound_q20_units='strictly less than 6 for the same quantized inputs',
                algorithm_scope='three arithmetic kernels; observation, environment and array transport remain host code')
    return meta


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--record', type=Path)
    parser.add_argument('--admitted', action='store_true')
    parser.add_argument('--shifts', action='store_true')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='cell12-native-') as folder:
        result = check(Path(folder), admitted=args.admitted, shifts=args.shifts)
    report = json.dumps(result, sort_keys=True, indent=2) + '\n'
    if args.record:
        args.record.write_text(report)
    print(report, end='')
