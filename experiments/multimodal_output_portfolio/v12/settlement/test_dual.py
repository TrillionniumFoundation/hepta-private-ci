"""Independent finite-dimensional checks. Run with PYTHONPATH=../structure."""
from itertools import combinations, product
import unittest

import numpy as np
from scipy.optimize import minimize_scalar

import consistent
import global_choice
import terminal
import trial


def direct_losses(actions, tables):
    # Direct coordinate differences avoid norm-dot cancellation in model.losses.
    txt = -np.sum(np.log(actions[0])[:, None] * tables[0], axis=2) / (4*np.log(8.))
    out = [txt]
    for i, weight in enumerate((1., 4., 4.), 1):
        out.append(weight * np.mean((actions[i][:, None] - tables[i])**2, axis=2))
    return np.stack(out, axis=1)


def direct_cost(p, loss):
    return np.log(np.sum(p * np.exp(2. * loss), axis=-1)) / 2.


def text_enum(q, token):
    # Enumerate every possible active subset of the seven competing tokens.
    choices = [i for i in range(8) if i != token]
    best = (np.inf, None)
    for active in product((False, True), repeat=7):
        group = np.array(choices)[list(active)]
        row = q.copy()
        t = (q[token] + q[group].sum()) / (consistent.RATIO + len(group))
        row[group] = t
        row[token] = consistent.RATIO * t
        if row[token] + 1e-14 < consistent.RATIO * max(row[choices]):
            continue
        value = -q @ np.log(row)
        if value < best[0]:
            best = (value, row)
    return best[1]


def geometric_projection(x, table, key, lo):
    # In two dimensions the solution is x, a perpendicular foot or a vertex.
    center = table[key]
    other = np.delete(table, key, axis=0)
    normals = other - center
    rhs = normals @ center + .5*(1-consistent.MARGIN)*np.sum(normals**2, axis=1)
    A = np.vstack([normals, np.eye(2), -np.eye(2)])
    b = np.r_[rhs, 1., 1., -lo, -lo]
    options = [x]
    for a, level in zip(A, b, strict=True):
        options.append(x - a * ((a @ x - level)/(a @ a)))
    for i, j in combinations(range(len(A)), 2):
        mat = A[[i, j]]
        if abs(np.linalg.det(mat)) > 1e-14:
            options.append(np.linalg.solve(mat, b[[i, j]]))
    feasible = [z for z in options if np.all(A @ z <= b + 2e-12)]
    return min(feasible, key=lambda z: (z-x) @ (z-x))


def tables():
    centers = trial.source()
    centers[0] = (centers[0] + 1e-6)/(1+8e-6)
    return centers


def three_labels():
    ids = np.array([[0, 0, 0, 0], [1, 1, 1, 1], [1, 1, 1, 2]])
    text = (np.eye(8)[ids].reshape(3, 32)+1e-6)/(1+8e-6)
    return [text] + [np.repeat([[.1], [.6], [.9]], width, axis=1)
                     for width in (32, 36, 108)]


class DualTests(unittest.TestCase):
    def test_tilted_losses_and_zero_mass(self):
        centers = tables()
        rng = np.random.default_rng(902)
        p = rng.dirichlet(np.full(64, .2), size=7)
        p[0] = np.eye(64)[2]
        p[1].fill(0.)
        p[1, [0, 2]] = .5
        outputs, bounds, _ = terminal.optimize(p, centers, tol=1e-11)
        values = direct_losses(outputs, centers)
        primal = direct_cost(p, values.mean(1))
        np.testing.assert_allclose(terminal.entropy_costs(p, values), primal, atol=2e-14)
        # Evaluate the Fenchel dual directly, including KL and the support mask.
        q = p * np.exp(2*values.mean(1))
        q /= q.sum(axis=1, keepdims=True)
        self.assertTrue(np.all(q[p == 0] == 0))
        row, col = np.nonzero(p)
        kl = np.bincount(row, weights=q[row, col]*np.log(q[row, col]/p[row, col]))
        inner = direct_losses([q @ c for c in centers], centers).mean(1)
        dual = np.sum(q*inner, axis=1) - kl/2
        np.testing.assert_allclose(primal-dual, bounds, atol=2e-14, rtol=1e-5)
        self.assertLessEqual(float(np.max(bounds)), 1e-11)
        for bad in (np.array([[1., -.1]]), np.array([[.5, .4]]),
                    np.array([[np.nan, 1.]]), np.array([1., 0.])):
            with self.assertRaises(ValueError):
                terminal.log_prior(bad)

    def test_joint_and_separate_against_scalar_primal_solutions(self):
        # For two states every best response is on the segment joining the
        # centers. Joint settlement uses one coefficient, independent tilts four.
        c = [z[[0, 63]] for z in tables()]
        p = np.array([[.17, .83]])
        def value(t, m):
            losses = direct_losses([((1-t)*z[0]+t*z[1])[None] for z in c], c)
            v = losses.mean(1) if m is None else losses[:, m]/4
            return float(direct_cost(p, v)[0])
        for collective in (True, False):
            actions, gap, _ = terminal.optimize(p, c, collective=collective, tol=1e-12)
            actual = direct_losses(actions, c)
            ids = [None] if collective else list(range(4))
            best = sum(minimize_scalar(value, args=(i,), bounds=(0, 1), method="bounded",
                                       options={"xatol": 1e-13}).fun for i in ids)
            measured = (direct_cost(p, actual.mean(1))[0] if collective
                        else direct_cost(p[:, None], actual/4).sum())
            self.assertGreaterEqual(measured, best-2e-13)
            self.assertLessEqual(measured, best+gap[0]+2e-13)

    def test_text_by_active_set_enumeration(self):
        rng = np.random.default_rng(321)
        q = rng.dirichlet(np.linspace(.45, 2, 8), size=30)
        q[:2] = np.array([[.125]*8, [.01, .01, .01, .01, .24, .24, .24, .24]])
        tok = np.arange(len(q)) % 8
        result = consistent.text_response(q, tok)
        np.testing.assert_allclose(result.sum(1), 1., atol=2e-14)
        for row, key, actual in zip(q, tok, result, strict=True):
            np.testing.assert_allclose(actual, text_enum(row, key), atol=1e-13, rtol=1e-12)

    def test_projection_by_faces_and_vertices(self):
        rng = np.random.default_rng(230)
        for lo in (0., -1.):
            for key in range(6):
                table = rng.uniform(lo, 1., (6, 2))
                for x in (table[key], rng.uniform(-2., 2., 2), np.array([1.6, -1.5])):
                    expected = geometric_projection(x, table, key, lo)
                    z, gap = consistent.project(x.copy(), table, key, lo)
                    self.assertTrue(np.all((z >= lo-1e-12) & (z <= 1+1e-12)))
                    margin = np.sum((z-table)**2, axis=1) - np.sum((z-table[key])**2)
                    floor = consistent.MARGIN*np.sum((table-table[key])**2, axis=1)
                    self.assertTrue(np.all(margin >= floor-3e-11))
                    delta = np.sum((x-z)**2) - np.sum((x-expected)**2)
                    self.assertGreaterEqual(delta, -5e-11)
                    self.assertLessEqual(delta, gap+5e-11)
                    self.assertLessEqual(gap, 1e-7)
        with self.assertRaises(ValueError):
            consistent.project(np.zeros(2), np.ones((2, 2)), 0, 0.)

    def test_map_cell_dual_with_binding_constraints(self):
        # Three labels, collinear media. States 1 and 2 share three text tokens.
        # The posterior mode is 0 while every unconstrained mean favors another code.
        c = three_labels()
        p = np.array([[.40, .31, .29]])
        new, bound, _ = consistent.solve(p, c, tol=1e-11)
        losses = direct_losses(new, c)
        np.testing.assert_array_equal(losses.argmin(-1), np.zeros((1, 4), dtype=int))
        q = p * np.exp(2*losses.mean(1))
        q /= q.sum()
        target = (q @ c[0]).reshape(4, 8)
        response = [np.array([text_enum(t, 0) for t in target]).reshape(1, 32)]
        # In this subspace each projection amounts to clipping one real coordinate.
        ceiling = .1 + .25*(1-consistent.MARGIN)
        for a, center in zip(new[1:], c[1:], strict=True):
            self.assertGreater((q @ center)[0, 0], ceiling)
            np.testing.assert_allclose(a, ceiling, atol=1e-10)
            response.append(np.full_like(a, ceiling))
        dual = np.sum(q*direct_losses(response, c).mean(1)) - .5*np.sum(q*np.log(q/p))
        primal = direct_cost(p, losses.mean(1))[0]
        self.assertGreaterEqual(primal-dual, -2e-13)
        self.assertLessEqual(primal-dual, bound[0]+2e-13)
        self.assertLessEqual(bound[0], 1e-11)

    def test_global_pruning_against_all_branches(self):
        c = three_labels()
        p = np.array([[.4, .31, .29], [.98, .01, .01], [1., 0., 0.],
                      [.01, .33, .66], [1/3, 1/3, 1/3]])
        # Compute penalized risk directly without the normalized shift in choose.
        penalty = .5
        y, actions, report = global_choice.choose(p, c, penalty)
        self.assertLess(report["examined"], report["possible"])
        self.assertGreater(report["changed"], 0)
        loss = direct_losses(actions, c)
        np.testing.assert_array_equal(loss.argmin(-1), np.repeat(y[:, None], 4, axis=1))
        actual = direct_cost(p, loss.mean(1) + penalty*(np.arange(3) != y[:, None]))
        full, lower = [], []
        for k in range(3):
            charge = penalty*(np.arange(3) != k)
            weighted = p*np.exp(2*charge)
            post = weighted/weighted.sum(1, keepdims=True)
            out, gap, _ = consistent.solve(post, c, tol=1e-11, code=np.full(len(p), k))
            v = direct_cost(p, direct_losses(out, c).mean(1)+charge)
            full.append(v)
            lower.append(v-gap)
        self.assertTrue(np.all(actual >= np.min(lower, axis=0)-1e-12))
        self.assertTrue(np.all(actual <= np.min(full, axis=0)+report["largest_gap"]+1e-12))

    def test_segment_ends_at_first_cell_boundary(self):
        c = tables()
        p = np.eye(64)[[2, 17, 49]]
        alt = [t[[32, 0, 50]] for t in c]
        out, t = terminal.coherent(p, c, alt)
        expected = np.repeat(p.argmax(1)[:, None], 4, axis=1)
        # Symmetric text endpoints put an exact semantic tie at t=1/2.
        self.assertTrue(np.all((t > 0) & (t <= .5 + 1e-12)))
        np.testing.assert_array_equal(direct_losses(out, c).argmin(-1), expected)
        future = [x + 2**-23*(y - z[p.argmax(1)]) for x, y, z in zip(out, alt, c, strict=True)]
        self.assertTrue(np.all((direct_losses(future, c).argmin(-1) != expected).any(1)))


if __name__ == "__main__":
    unittest.main()
