"""Executable checks for the arithmetic, information boundary, and finite study."""
from collections import defaultdict, Counter
from fractions import Fraction as F
from itertools import product
import json
import unittest

from run import RESULTS, SEAL, seal, WORLDS, GROUPS, TRACE, exact
from sensor import (np, e, Codebook, infer, rank_delta, intersect, hits, select, J, MASS,
                    EMPTY, record, HALF, TINY)
from bench import (Trial, CASES, METHODS, ARMS, upset, calibrate, audit)


def fractional(x, a, b, r):
    lo, hi = F(0), F(1)
    for p, q, s in zip(x, a, b, strict=True):
        c, d = F(float(p)) - F(float(q)), F(float(s)) - F(float(q))
        if not d:
            if abs(c) > F(r):
                return False
        else:
            z = sorted(((c-F(r))/d, (c+F(r))/d))
            lo, hi = max(lo, z[0]), min(hi, z[1])
    return lo <= hi


class Geometry(unittest.TestCase):
    def test_contact(self):
        x, u, v = np.array([.25, .75]), np.zeros(2), np.ones(2)
        self.assertTrue(intersect(x, u, v, .25))
        self.assertTrue(intersect(x, v, u, .25))
        self.assertFalse(intersect(x, u, v, np.nextafter(.25, 0)))
        self.assertEqual(list(hits(x, u[None], v[None], 0)), [])
        self.assertTrue(intersect([0.], [-np.nextafter(0., 1.)], [1.], 0))
        self.assertFalse(intersect([0.], [np.nextafter(0., 1.)], [1.], 0))

    def test_integer_filter_vs_fraction(self):
        rng = np.random.default_rng(713)
        for _ in range(600):
            a, b, x = rng.standard_normal((3, 4))
            a[0] = b[0]
            x[0] = a[0]
            r = float(rng.choice([.0, .125, 1.0, TINY, HALF]))
            if rng.integers(2):
                x = (a + b)/2
            ok = fractional(x, a, b, r)
            self.assertEqual(ok, intersect(x, a, b, r))
            self.assertEqual(ok, bool(list(hits(x, a[None], b[None], r))))

    def test_same_observation_is_not_identification(self):
        a = np.zeros((2, 33))
        b = np.ones((2, 33))
        target = np.column_stack((np.zeros(2), a))
        x = np.full(33, .5)
        self.assertEqual(select(x, target, a, b, [0, 1], HALF), ('ambiguous', None))
        self.assertEqual(select(x, target, a, b, [0, 0], HALF), ('edit', 0))
        self.assertEqual(select(x * 3, target, a, b, [0, 0], HALF), ('outside', None))
        self.assertEqual(select(a[0]+TINY, target, a, b, [0, 0], HALF), ('protect', None))


class E6(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rule, cls.static, cls.fit = calibrate()
        cls.p = e.worlds.sample(e.TRAIN, 1, 'protection')[0]
        cls.p['read_delay'] = [2]*6
        cls.p['reliability'] = [.6, .9] * 3

    def test_notice_only(self):
        mid = record(self.p, 0, EMPTY, 2, None)
        self.assertEqual(mid, ((), 0))
        self.assertEqual(record(self.p, 1, mid, 1, True), ((0,), None))
        self.assertEqual(record(self.p, 1, mid, 1, False), EMPTY)
        for t, led, a, val in ((0, EMPTY, 2, True), (1, mid, 1, 0),
                               (1, mid, 2, True), (1, mid, 1, None)):
            with self.assertRaises(ValueError):
                record(self.p, t, led, a, val)
        for sources in ((0, 1), (3,), (-1,)):
            with self.assertRaises(ValueError):
                Codebook(self.p, 3, sources, self.rule)

    def test_reconstruct_all_three_bits(self):
        book = Codebook(self.p, 6, (0, 2, 4), self.rule)
        for bits in product((0, 1), repeat=3):
            s = e.CTX.initial(self.p)
            for bit in bits:
                s = e.child(self.p, e.child(self.p, s, 2, None), 1, bit)
            x = e.view(e.BASE, self.p, s)
            np.testing.assert_array_equal(book.targets[book.bits.index(bits)], x[J])
            for mode in ('point', 'line', 'box'):
                self.assertEqual(book.decode(x[MASS], mode)[0], 'protect')
            for case in ('early', 'blend', 'half', 'partial'):
                z = upset(self.p, s, x, case)
                status, target, result = book.decode(z[MASS], 'box')
                self.assertIn(status, ('edit', 'ambiguous', 'protect'))
                if status == 'edit':
                    self.assertEqual(result, bits)
                    np.testing.assert_array_equal(target, x[J])
        for x in (np.ones(33, dtype='f4'), np.full(33, np.nan), np.ones(32)):
            with self.assertRaises(ValueError):
                book.decode(x, 'box')

    def test_rank_and_identity(self):
        p = self.p
        s = e.child(p, e.child(p, e.CTX.initial(p), 2, None), 1, 1)
        x = e.view(e.BASE, p, s)
        z = upset(p, s, x, 'early')
        w = e.NET['w1'].copy()
        d = rank_delta(w, z, x[J])
        self.assertEqual(np.linalg.matrix_rank(d), 1)
        np.testing.assert_allclose(d @ z[J], w[:, J] @ (x[J] - z[J]), rtol=0, atol=1e-14)
        q = infer(e.BASE, z, x[J], rank=True)
        np.testing.assert_allclose(q, infer(e.BASE, x), rtol=0, atol=2e-14)
        np.testing.assert_array_equal(e.NET['w1'], w)
        with self.assertRaises(ValueError):
            rank_delta(w, np.zeros(85), x[J])

    def test_identical_signal_flips(self):
        p = self.p
        s = e.child(p, e.CTX.initial(p), 2, None)
        x, y = (e.child(p, s, 1, b) for b in (0, 1))
        z = upset(p, x, e.view(e.BASE, p, x), 'invert')
        np.testing.assert_array_equal(z, e.view(e.BASE, p, y))
        self.assertEqual(Codebook(p, 2, (0,), self.rule).decode(z[MASS], 'box')[0], 'protect')

    def test_static_same_calibration(self):
        self.assertEqual(SEAL.read_bytes(), seal(self.fit))
        self.assertEqual(self.rule, 'early')
        self.assertEqual(self.fit['paired_mass_mse']['early'], 0)
        self.assertEqual(sum(v == 0 for v in self.fit['paired_mass_mse'].values()), 1)
        d = e.collect()
        for k, name in [('x', 'clean_sha'), ('clock', 'fault_sha')]:
            self.assertEqual(e.sha(d[k][:, J].tobytes()), self.fit[name])
        keep = [k for k in range(85) if k not in J]
        np.testing.assert_array_equal(e.NET['w1'][:, keep], self.static.network['w1'][:, keep])

    def test_dag(self):
        tr = Trial(self.p, self.rule, self.static)
        report = defaultdict(Counter)
        plans = tr.policies(report)
        self.assertEqual(len(plans), len(ARMS))
        for k, trace in tr.traces.items():
            audit(trace, tr.tree.states[k])
        for method in ('point', 'line', 'box', 'rank'):
            self.assertEqual(report['clean', method]['edit'], 0)
            self.assertEqual(report['clean', method]['clean_plans_changed'], 0)


class Results(unittest.TestCase):
    def test_cross_checks(self):
        data = json.loads(RESULTS.read_bytes())
        self.assertEqual(data['seal'], e.sha(SEAL.read_bytes()))
        self.assertEqual(data['tested'], WORLDS * len(ARMS))
        for case in CASES:
            doc = data['study'][case]
            self.assertEqual(len(doc['leave_box']), GROUPS)
            for method in METHODS:
                row = doc['rows'][method]
                self.assertEqual(row['own_states'], sum(row.get(k, 0) for k in
                                 ('none', 'protect', 'edit', 'ambiguous', 'outside')))
                self.assertLessEqual(row['worst']['box'][0] / exact.S, min(row['gain']) + 1e-15)
                self.assertEqual(not row['flips'], not row['clean_plans_changed'])
                if method in ('point', 'line', 'box'):
                    extra = data['diagnostic_paths'][case + '/' + method]
                    self.assertEqual(extra['states'], TRACE * 7)
            self.assertEqual(doc['rows']['raw']['worst']['box'], [0, 0])
            if doc['rows']['box']['identical_to_rank']:
                self.assertEqual(doc['rows']['box']['J'], doc['rows']['rank']['J'])
        self.assertGreater(data['alias']['opposite_clean_action'], 0)


if __name__ == '__main__':
    unittest.main()
