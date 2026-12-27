"""Exact, synthetic non-identifiability of events after 24-point thinning.

This proves an input limitation. It is not a forecast experiment.
"""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path


def thin(rows):
    chosen = []
    for row in reversed(rows):
        if not chosen or chosen[-1][0] - row[0] >= 10_000:
            chosen.append(row)
        if len(chosen) == 24:
            break
    assert len(chosen) == 24
    return list(reversed(chosen))


def events(rows):
    initial = F(rows[0][1] + rows[0][2], 2)
    reference = initial
    first, last, count = 0, 0, 0
    for _, bid, ask in rows[1:]:
        mid = F(bid + ask, 2)
        initial_move = (mid - initial) / initial
        if first == 0 and abs(initial_move) >= F(1, 10_000):
            first = 1 if initial_move > 0 else -1
        reset_move = (mid - reference) / reference
        if abs(reset_move) >= F(1, 10_000):
            last = 1 if reset_move > 0 else -1
            count += 1
            reference = mid
    return dict(first_passage=first, resets=count, last_reset=last)


def path(sign):
    rows = []
    for t in range(-230_000, 1, 2_500):
        move = sign * (150 if t == -227_500 else -150 if t == -225_000 else 0)
        mid = 1_000_000 + move
        rows.append([t, mid - 1, mid + 1])
    return rows


def main():
    a, b, flat = path(1), path(-1), path(0)
    sparse = thin(a)
    assert len(a) == len(b) == len(flat) == 93 and thin(b) == thin(flat) == sparse
    assert all(y[0] - x[0] == 2_500 for x, y in zip(a, a[1:]))
    assert events(a) == dict(first_passage=1, resets=3, last_reset=1)
    assert events(b) == dict(first_passage=-1, resets=3, last_reset=-1)
    assert events(sparse) == dict(first_passage=0, resets=0, last_reset=0)
    assert events(flat) == events(sparse)
    out = dict(
        schema='hepta.wsp.thinning-alias-proof.v1',
        synthetic=True,
        input_contract='24 quotes, backwards >=10 seconds, 230-second common window',
        dense_points=93,
        sparse_points=24,
        barrier_relative='1/10000',
        shared_sparse_sha256=sha256(json.dumps(sparse, separators=(',', ':')).encode()).hexdigest(),
        dense_a=events(a), dense_b=events(b), dense_flat=events(flat), sparse=events(sparse),
        balanced_a_b_bayes=dict(first_or_last_direction_classification_error='1/2', single_probability_squared_error='1/4'),
        scope='Any fixed mapping of the retained input has the same output on both paths. External dense observations or parameter updates conditioned on them add information and are outside this fixed-input result.',
        limits='No statement that historical events predict future returns or that either synthetic path occurs in the observed market.'
    )
    p = Path(__file__).with_name('alias.json')
    p.write_text(json.dumps(out, indent=2) + '\n')
    print(json.dumps(out))


if __name__ == '__main__':
    main()
