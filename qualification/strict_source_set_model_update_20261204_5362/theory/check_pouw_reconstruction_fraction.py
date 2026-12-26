#!/usr/bin/env python3
"""Exact rational cross-checks of a fixed theory draft; no model/native execution."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import subprocess
import time

SOURCE = Path(__file__).with_name('POUW_RECONSTRUCTED_SOURCE.zh-CN.md')
SOURCE_SHA = '8d1af0b493dcf89446b958bad97f88e8567c7e8bcb4d8febd660f69f5bc99c54'
REPO = '/tmp/hepta-native-memory-recovery-5362-v2'
REF = '61361a05ab7e5f57e301d2472ac258a83ff66c62'


def transpose(a):
    return [list(row) for row in zip(*a)]


def multiply(a, b):
    return [[sum((x * y for x, y in zip(row, col)), F(0))
             for col in transpose(b)] for row in a]


def inverse(a):
    n = len(a)
    aug = [[F(x) for x in row] + [F(i == j) for j in range(n)]
           for i, row in enumerate(a)]
    for col in range(n):
        pivot = next(i for i in range(col, n) if aug[i][col])
        aug[pivot], aug[col] = aug[col], aug[pivot]
        scale = aug[col][col]
        aug[col] = [v / scale for v in aug[col]]
        for row in range(n):
            if row != col:
                scale = aug[row][col]
                aug[row] = [v - scale * w for v, w in zip(aug[row], aug[col])]
    return [row[n:] for row in aug]


def ridge(z, y, parent, lam):
    gram = multiply(z, transpose(z))
    rhs = multiply(y, transpose(z))
    for i in range(len(gram)):
        gram[i][i] += lam
    for i in range(len(rhs)):
        for j in range(len(rhs[i])):
            rhs[i][j] += lam * parent[i][j]
    return multiply(rhs, inverse(gram))


def squared_distance(a, b):
    return sum(((x - y) ** 2 for ra, rb in zip(a, b)
                for x, y in zip(ra, rb)), F(0))


def serial(matrix):
    return [[str(v) for v in row] for row in matrix]


def main():
    started = time.perf_counter()
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == SOURCE_SHA
    parent = [[F(0), F(1, 2)], [F(1, 2), F(1, 4)]]
    z, y = [[F(0)], [F(1)]], [[F(1)], [F(0)]]
    fitted = ridge(z, y, parent, F(1))
    assert fitted == [[F(0), F(3, 4)], [F(1, 2), F(1, 8)]]
    old_sse = squared_distance(multiply(parent, z), y)
    new_sse = squared_distance(multiply(fitted, z), y)
    regularizer = squared_distance(fitted, parent)
    assert (old_sse, new_sse, regularizer) == (F(5, 16), F(5, 64), F(5, 64))
    assert new_sse + regularizer == F(5, 32)
    rows = []
    for name, x, target in [('s', F(0), 0), ('a', F(1), 0), ('c', F(9, 8), 1)]:
        feature = [[x], [F(1)]]
        old = [v[0] for v in multiply(parent, feature)]
        new = [v[0] for v in multiply(fitted, feature)]
        assert all((v * 2**24).denominator == 1 for v in [x, *old, *new])
        rows.append({'name': name, 'x': str(x), 'target': target,
                     'parent': list(map(str, old)), 'candidate': list(map(str, new)),
                     'parent_action': max(range(2), key=old.__getitem__),
                     'candidate_action': max(range(2), key=new.__getitem__)})
    assert [(r['parent_action'], r['candidate_action']) for r in rows] == [(0, 0), (1, 0), (1, 0)]
    retention = [[F(1, 4)], [F(1)]]
    old_retention = squared_distance(multiply(parent, retention), y)
    new_retention = squared_distance(multiply(fitted, retention), y)
    assert (old_retention, new_retention) == (F(25, 64), F(1, 8))
    iid_cases = []
    for n in [1, 2, 3, 16, 256]:
        candidate = ridge([[F(0)] * n, [F(1)] * n], [[F(1)] * n, [F(0)] * n], parent, F(1))
        assert candidate[0][1] == (F(n) + F(1, 2)) / (n + 1)
        assert candidate[1][1] == F(1, 4 * (n + 1))
        gaps = []
        for x in [F(1), F(9, 8)]:
            out = [v[0] for v in multiply(candidate, [[x], [F(1)]])]
            assert out[0] > out[1]
            gaps.append(str(out[0] - out[1]))
        iid_cases.append({'n': n, 'a_c_action_margins': gaps})
    full_z = [[F(-1), F(0), F(2)], [F(1), F(1), F(1)]]
    full_y = [[F(1), F(0), F(1)], [F(0), F(1), F(0)]]
    lam, copies = F(3, 7), 5
    repeated = ridge([row * copies for row in full_z], [row * copies for row in full_y], parent, lam)
    reduced = ridge(full_z, full_y, parent, lam / copies)
    assert repeated == reduced
    occupancy = []
    for horizon in [1, 2, 7, 20]:
        for epsilon in [F(1, 17), F(1, 2), F(1)]:
            direct = sum((1 - (1 - epsilon)**t for t in range(1, horizon + 1)), F(0))
            closed = horizon - (1 - epsilon) * (1 - (1 - epsilon)**horizon) / epsilon
            assert direct == closed
            assert direct <= min(F(horizon), epsilon * horizon * (horizon + 1) / 2)
            if horizon == 2:
                assert direct == 3 * epsilon - epsilon**2
            occupancy.append({'T': horizon, 'epsilon': str(epsilon), 'loss': str(direct)})
    code = []
    for path, expected in [
        ('codex-rs/hepta-neuron/src/cell_head.rs', '2d61547d8d36cbb19a4972435c2a2ca4e070f43cf4069d91c249c436a42b26fd'),
        ('codex-rs/hepta-neuron/src/cell_head_ridge.rs', 'b93056ee5e798f062678f223521d50c57f8edc1839f5bc0f7025c9385857b509'),
    ]:
        data = subprocess.check_output(['git', '-C', REPO, 'show', REF + ':' + path])
        sha = hashlib.sha256(data).hexdigest()
        assert sha == expected
        code.append({'path': path, 'sha256': sha, 'ref': REF})
    result = {'profile': 'independent-exact-rational-check-only-not-native',
              'theory_sha256': SOURCE_SHA, 'candidate': serial(fitted),
              'training_sse_parent_candidate_regularizer': list(map(str, [old_sse, new_sse, regularizer])),
              'rows': rows, 'retention_sse': list(map(str, [old_retention, new_retention])),
              'iid_cases_finite_cross_checks_not_general_proof': iid_cases,
              'full_rank_copy_reduced_lambda_equal': serial(repeated),
              'occupancy_cases': occupancy, 'numeric_source_checks': code,
              'native_rust_or_model_execution': False, 'wall_seconds': time.perf_counter() - started}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
