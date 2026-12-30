"""Independent low-dimensional roots, tied policies and omission adversaries."""
from itertools import combinations
from replay import np, Panel, ACTIONS, GA, DAY
from roots import Arrangement, positive, coefficients, tilt, directions


def test():
    A = np.array([0., 0., 1., 1., -1., 0., 1., 0.])
    B = np.array([1., 0., -2., -3., 1., -1., 0., 0.])
    C = np.array([-1., 1., 1., 2., 0., -1., 1., 0.])
    roots = positive(A, B, C)
    inf = np.inf
    np.testing.assert_allclose(roots, [[1., inf], [inf, inf], [1., 1.], [1., 2.], [1., inf],
                                       [inf, inf], [inf, inf], [inf, inf]])
    # (x-1)^2 is strictly positive on both sides and tied at the root.
    shape = (1, 1, 2)
    arr = Arrangement(np.array([1., 0.]).reshape(shape), np.array([-2., 0.]).reshape(shape),
                      np.array([1., -1.]).reshape(shape))
    assert arr.cells(np.arange(3)).ravel().tolist() == [1, 0, 1]
    rng = np.random.default_rng(16719)
    t = np.repeat(np.arange(6), 4) * DAY + np.tile(np.arange(4), 6) * 900000
    ix = np.delete(np.arange(24), [1, 8, 18])
    pay = rng.normal(size=(24, 3, 2))
    pay[..., 1] = np.abs(pay[..., 1])
    pay[[1, 3, 12], 0] = np.nan
    panel = Panel('toy', t, ix, rng.normal(size=(len(ix), 7)), rng.random(len(ix)) * .4,
                  pay, np.zeros((4, 3)), np.array([-13, -6, -2, 0, 2, 6, 13]))
    ab = (.40, np.full(7, .60 / 7))
    terms = panel.coefficients(*ab)
    for _, i, j in directions():
        arr = Arrangement(*coefficients(terms, i, j))
        ids = np.flatnonzero(arr.stable)
        got = panel.paths(arr.cells(2 * ids))
        for path, cell in zip(got, ids):
            assert np.array_equal(path, panel.direct(*ab, tilt(i, j) * float(arr.doses[cell])))
    paths = rng.integers(0, 81, (50, 6))
    c, lo, missing, counts, rel = panel.metrics(paths, .5, paths[0])
    for row, path in enumerate(paths):
        act = ACTIONS[path]
        first = ACTIONS[paths[0]]
        assert counts[row].sum() == np.count_nonzero(act)
        for j in range(3):
            def replay(a, bound):
                v = np.where(a != 0, a * pay[:, j, 0].reshape(6, 4) - pay[:, j, 1].reshape(6, 4) - .5, 0.)
                val = np.zeros(6)
                for k in range(3, -1, -1):
                    val = np.where(np.isfinite(v[:, k]), np.clip(v[:, k] + GA * val, -4., 4.), bound)
                return np.nansum(v, axis=1), val, np.isnan(v).sum()
            cash, low, m = replay(act, -4.)
            _, high, _ = replay(first, 4.)
            assert m == missing[row, j]
            for raw, expected in ((cash, c), (low, lo), (low - high, rel)):
                worst = min(np.delete(raw, w).sum() for k in range(3) for w in combinations(range(6), k))
                np.testing.assert_allclose(worst, expected[row, j], atol=1.e-11)
    # Duplicate the first two days later in the archive without timestamp overlap.
    panel.t[-8:] = panel.t[:8] + 3600000
    panel.__post_init__()
    a = rng.normal(size=(4, 6, 3))
    expected = np.stack([a[:, panel.days == d].sum(1) for d in range(4)], axis=1)
    direct = np.min(np.stack([np.delete(expected, r, axis=1).sum(1) for k in range(3)
                             for r in combinations(range(4), k)]), axis=0)
    np.testing.assert_allclose(direct, panel.worst(a), atol=1.e-11)
    print('all 28 direction checks, exact ties and explicit omissions passed')


if __name__ == '__main__':
    test()
