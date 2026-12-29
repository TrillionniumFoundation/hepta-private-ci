"""Local unit checks require only NumPy, no snapshot or previous repo files."""
from pathlib import Path
import tempfile
import unittest

import numpy as np

from audit import differences, same
from collapse import contract
from moments import roulette, table
from replay import checked, draw, moment, paths, risk, write_read


class Check(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.file = Path(self.temp.name)/'head.f32'
        self.heads, self.digest = write_read(self.file)
        self.pair = np.array([[0., 1.], [.2, .7], [.9, .9], [.1, .1]])

    def test_bytes(self):
        self.assertEqual(self.file.stat().st_size, 240)
        self.file.write_bytes(self.file.read_bytes()[1:])
        with self.assertRaises(ValueError):
            checked(self.file, self.digest)

    def test_sum_and_clock(self):
        p, d, law = paths(self.pair, self.heads)
        self.assertEqual(law.shape, (4, 4, 21))
        np.testing.assert_allclose(law.sum(axis=2), 1., atol=1.e-14, rtol=0.)
        self.assertEqual(np.bincount(d).tolist(), [1, 4, 16])
        np.testing.assert_array_equal(p[:, 0], self.pair.mean(axis=1))
        np.testing.assert_allclose(p[0, [1, 2, 3]], [.125, .03125, .78125])

    def test_common_draws(self):
        _, _, law = paths(self.pair, self.heads)
        cdf = law.cumsum(axis=2)[:, :, :-1]
        u = np.linspace(0, 1, 2000, endpoint=False)[None, :]
        idx = draw(cdf, np.full_like(u, 1, dtype=int), u)
        np.testing.assert_array_equal(idx[:, :, 0], 0)
        for k in range(4):
            np.testing.assert_array_equal(idx[0, :, k+1], np.searchsorted(cdf[k, 1], u[0], side='right'))
        with self.assertRaises(ValueError):
            draw(cdf, np.zeros((1, 1), int), np.ones((1, 1)))

    def test_closed_form_dominates(self):
        p, _, law = paths(self.pair, self.heads)
        mean = contract(self.pair, self.heads)
        np.testing.assert_allclose(mean, (law*p).sum(axis=2), atol=1e-14, rtol=0.)
        for bit in (0, 1):
            for eta in (0., .1, 1.5, 6.):
                full = (law*moment((p-bit)**2, eta)).sum(axis=2)
                self.assertTrue(np.all(risk(full, eta) >= (mean-bit)**2 - 1e-12))
        self.heads[0, 1, 1] = .01
        with self.assertRaises(ValueError):
            contract(self.pair, self.heads)

    def test_gradient_by_fd(self):
        for h in (4, 64, 256):
            row = table(h)
            self.assertAlmostEqual(row['finite_difference'], row['root_gradient'], places=9)
            self.assertAlmostEqual(row['omitted_score']+row['omitted_path'], row['root_gradient'])
            self.assertLess(row['one'], 0)
            self.assertGreater(row['two'], 0)

    def test_roulette_cap(self):
        r = roulette()
        ref = r['cases'][1]['expected_gradient']
        for row in r['cases'][2:]:
            self.assertAlmostEqual(row['bias'], -ref*r['a']**(row['cap']+1), places=14)
        k = r['min_cap_abs_bias_1e_6']
        self.assertLessEqual(abs(ref)*r['a']**(k+1), 1e-6)
        self.assertGreater(abs(ref)*r['a']**k, 1e-6)

    def test_archive_tolerance(self):
        rows = list(differences([65536., 1.], [65536.+1.e-10, 1.+1.e-10]))
        self.assertEqual([x[1] for x in rows], [False, True])
        with self.assertRaises(ValueError):
            same(dict(value=[1.]), dict(value=[1.1]))


if __name__ == '__main__':
    unittest.main()
