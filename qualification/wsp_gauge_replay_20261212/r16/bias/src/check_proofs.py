"""Cross-check the proof relaxations on pinned inputs, independent of LP solver."""
from itertools import product
from replay import np, OUT, sha, json, HISTORY, PIN, SAMPLE, read
from certificate import check_leaf, ROOTS, obligations, UNIT, split
import certificate, joint_bound, row_bound


def integrity():
    doc = json.loads((OUT / 'certificate.json').read_text())
    matrices = next(obligations())
    leaf = doc['cases'][0][0]
    vertices = ROOTS[0]
    while 'edge' in leaf:
        vertices = next(split(vertices, *leaf['edge']))
        leaf = leaf['children'][0]
    check_leaf(matrices, vertices, leaf['leaf'])
    # Zero witnesses, negated witnesses and a different
    # halfspace orientation are not valid certificates.
    for proposal in ([], [[0, -1]], [[0, 0]]):
        try:
            check_leaf(matrices, vertices, proposal)
        except AssertionError:
            continue
        raise AssertionError('bad multiplier was accepted')
    try:
        check_leaf(-matrices, vertices, leaf['leaf'])
    except AssertionError:
        pass
    else:
        raise AssertionError('inverted inequalities were accepted')


def check_oriented():
    rng = np.random.default_rng(1835001)
    count = 0
    with np.load(SAMPLE, allow_pickle=False) as base:
        for key in HISTORY:
            x = read(base, key, base)
            for _ in range(60):
                i = int(rng.integers(x.n))
                a = 1 if rng.integers(2) else -1
                exercise = bool(rng.integers(2))
                k = int(rng.integers(2))
                # Supply a random ordinary affine calibration and an arbitrary
                # common exponential tilt, then independently expand both.
                theta = rng.dirichlet(np.ones(8))
                tilt = rng.dirichlet(np.ones(7))
                b = theta[1:]
                compressed = np.array([theta[0], b[:2].sum(), b[2] + .5*b[3],
                                       b[4] + .5*b[3], b[5:].sum()])
                assert abs(compressed.sum() - 1.) < 1.e-12
                e = np.exp(x.z[i] - x.z[i].max()) * tilt
                h = x.H[i, k, 0 if a > 0 else 1]
                true = (1 if exercise else -1) * (theta[0] * (e @ h) + e.sum() * (b @ h))
                m = certificate.obligation(x, i, a, exercise, (k + 1,))
                approx = compressed @ (m / UNIT) @ tilt
                assert -1.e-14 <= approx - true < 2.e-13
                count += 1
    return count


def check_row():
    # Verify the six-cut relaxation against all 128 box corners at uniform
    # diameter with independently evaluated class logits.
    rng = np.random.default_rng(8318161)
    corners = np.array(list(product((0., 1.), repeat=7)))
    count = 0
    for panel in row_bound.panels():
        for _ in range(36):
            i = int(rng.integers(panel.n))
            side = 1 if rng.integers(2) else -1
            exercise = bool(rng.integers(2))
            r = int(rng.integers(2))
            probe = row_bound.Constraint(panel, i, side, exercise, (r+1,))
            probe.distance = np.full(6, probe.distance.max())
            step = int(rng.integers(1, 10000))
            radius = (probe.distance.max() + 1.) / 1.e6 * step / row_bound.STEP
            scores = panel.z[i] + radius * corners
            p = np.exp(scores - scores.max(1, keepdims=True))
            p /= p.sum(1, keepdims=True)
            h = panel.H[i, r, 0 if side > 0 else 1] * (1. if exercise else -1.)
            exact = (p @ h).max()
            relaxed = probe.coefficient(step)[0] / UNIT
            assert -1.e-13 <= relaxed - exact < 1.e-8
            count += 1
    return count


if __name__ == '__main__':
    assert __debug__ and sha(SAMPLE) == PIN
    integrity()
    print('oriented checks', check_oriented(), 'all-corner checks', check_row())
    print('pure leaves', certificate.verify(OUT / 'certificate.json')['leaves'])
    row_bound.verify(OUT / 'row_proof.json')
    joint_bound.verify(OUT / 'joint_proof.json')
