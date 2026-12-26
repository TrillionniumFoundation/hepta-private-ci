"""Exhaust small input boxes and verify the pooled ReLU majorant."""
import itertools
import os
for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[key] = '1'
import numpy as np
from activity import pooled, policies
from radius import bounded
from cohort import anonymous


def main():
    rng = np.random.default_rng(881981)
    corners = np.asarray(list(itertools.product((0., 1.), repeat=8)))
    for _ in range(100):
        A, b, W = rng.normal(size=(12, 8)), rng.normal(size=12), rng.normal(size=(6, 12))
        A[0] = -np.abs(A[0])
        b[0] = -1.
        b[1] = np.abs(A[1]).sum() + 1.
        A[2] = A[3] * 2.
        b[2] = b[3] * 2.
        q, anchor, guard = pooled(A, b, W)
        responses = np.maximum(0., corners @ A.T + b) @ q
        np.testing.assert_allclose((responses[0] + responses[-1]) * .5, anchor)
        assert q[0] == 0. and q.min() >= 0.
        assert responses.max() <= guard + 1.e-11
    active = 0
    X = rng.uniform(0., 1., size=(200, 20))
    for seed in range(50):
        A, b = rng.normal(size=(32, 20)), rng.normal(size=32)
        W, c = rng.normal(size=(10, 32)), rng.normal(size=10)
        W[0] *= .05
        masked, order = anonymous((A, b, W, c), seed)
        p = policies(A, b, W, c)
        p1 = policies(*masked.values())
        H = np.maximum(0., X @ A.T + b)
        H1 = np.maximum(0., X @ masked['A'].T + masked['b'])
        for label, (i, step, delta) in p.items():
            j, step1, delta1 = p1[label]
            assert i == (int(order[j]) if j >= 0 else -1)
            np.testing.assert_allclose(H @ delta + step, H1 @ delta1 + step1, atol=1.e-10)
            if label == 'certified' and i >= 0:
                active += 1
                assert np.max(H @ delta + step) <= bounded(A, b, W, c)[1] + 1.e-10
    assert active >= 25
    print('100 cube tests and 50 reparameterizations passed')


if __name__ == '__main__':
    main()
