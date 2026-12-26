"""Independent finite-menu enumeration and Parseval checks."""

import itertools

import numpy as np

from allocate import CODES, COLOR, SHAPE, fit, learn_basis, route, solve


def check():
    rng = np.random.default_rng(80851)
    trials = 0
    for k in range(1, 7):
        for repeat in range(16):
            cost = rng.integers(0, 100, size=(k, 4), dtype=np.int64)
            if repeat == 0:
                cost.fill(0)
            best = np.full(13, 100000, dtype=np.int64)
            for bits in itertools.product(range(4), repeat=k):
                if sum(bits) <= 12:
                    loss = sum(cost[i, b] for i, b in enumerate(bits))
                    best[sum(bits)] = min(best[sum(bits)], loss)
            expected = np.minimum.accumulate(best)
            result = solve(cost, 12)
            np.testing.assert_array_equal(result[0], expected)
            for b in range(13):
                allocation = route(cost, result, b)
                assert (
                    allocation.sum() <= b
                    and sum(cost[i, j] for i, j in enumerate(allocation))
                    == best[: b + 1].min()
                )
                trials += 1
    np.testing.assert_allclose(COLOR @ COLOR.T, np.eye(3), rtol=0, atol=4e-16)
    print("enumerated", trials, flush=True)
    frames = rng.integers(0, 256, size=(23, *SHAPE), dtype="u1")
    prob = rng.uniform(0.1, 1, len(frames))
    prob /= prob.sum()
    fixed, basis = learn_basis(frames, prob)
    for k in CODES:
        for obj, d in fit(frames, prob, k, fixed, basis):
            assert d["bits"] <= obj.budget
            print(k, obj.budget, d["bits"], d["unclipped_mse"], flush=True)


if __name__ == "__main__":
    check()
