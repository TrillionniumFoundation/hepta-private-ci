"""Small checks for the isolated planner. No training, validation or image files."""
import os
for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[key] = '1'
import numpy as np
from edit import edit, geometry, plan


def test_extrema():
    # TV is maximal at the symmetric prior log odds -delta/2.
    for delta in (.0001, .1, 1., 2., 4., 10.):
        p0 = 1. / (1. + np.exp(delta / 2.))
        p = np.r_[np.linspace(0., 1., 1025), p0]
        tv = (np.exp(delta) * p / (1. + np.expm1(delta) * p) - p)
        np.testing.assert_allclose(np.max(tv), np.tanh(delta / 4.), atol=1.e-13)
        assert np.min(tv) >= -1.e-13


def test_symmetric():
    n = 10
    A = W = np.eye(n)
    b = c = np.zeros(n)
    assert plan(geometry(A, b, W, c)) == (-1, 0.)
    for weights in (np.zeros_like(W), np.ones_like(W)):
        assert plan(geometry(A, b, weights, c)) == (-1, 0.)
        np.testing.assert_array_equal(edit(A, b, weights, c), c)
    assert plan(geometry(-A, b, W, c)) == (-1, 0.)
    invalid = W.copy()
    invalid[0, 0] = np.nan
    try:
        geometry(A, b, invalid, c)
    except ValueError:
        pass
    else:
        raise AssertionError('nonfinite parameters must be rejected')


def test_randomized():
    rng = np.random.default_rng(125528)
    nonzero = 0
    for _ in range(100):
        A = rng.normal(size=(32, 64))
        b = rng.normal(size=32)
        W = rng.normal(size=(10, 32))
        c = rng.normal(size=10)
        W[0] *= .05
        out = rng.permutation(10)
        h = rng.permutation(32)
        s = 2. ** rng.uniform(-7., 7., size=32)
        shift = rng.normal(size=32)
        transformed = (A[h] * s[:, None], b[h] * s, (W[out][:, h] + shift) / s, c[out] + 5.)
        k, d = plan(geometry(A, b, W, c))
        j, z = plan(geometry(*transformed))
        if k >= 0:
            nonzero += 1
            assert out[j] == k and j >= 0
        else:
            assert j == -1
        np.testing.assert_allclose(d, z, rtol=1.e-10)
        got = edit(A, b, W, c) - c
        expected = np.zeros_like(c)
        if k >= 0:
            expected[k] = d
        np.testing.assert_allclose(got, expected)
    assert nonzero > 50


if __name__ == '__main__':
    test_extrema()
    test_symmetric()
    test_randomized()
    print('parameter-only checks passed')
