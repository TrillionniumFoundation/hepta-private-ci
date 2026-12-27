import json
from copy import deepcopy
from itertools import product
import unittest

import refine as r
from sensor import e, np, MASS, J


class Extended(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = e.worlds.sample(e.TRAIN, 1, 'protection')[0]
        cls.p['read_delay'] = [2]*6
        cls.p['reliability'] = [.6, .9] * 3
        cls.book = r.Grid(cls.p, 6, (0, 2, 4), 'early')

    def test_entire_discrete_domain_on_one_calendar(self):
        accepted = 0
        total = 0
        for bits in product((0, 1), repeat=3):
            s = e.CTX.initial(self.p)
            for bit in bits:
                s = e.child(self.p, e.child(self.p, s, 2, None), 1, bit)
            target = e.view(e.BASE, self.p, s)[J]
            for choose in product(range(4), repeat=3):
                altered = deepcopy(s)
                for flag, rec in zip(choose, altered['history'], strict=True):
                    if flag & 1:
                        rec['observation_tick'] -= 1
                    if flag & 2:
                        rec['reliability'] = .6
                v = e.view(e.BASE, self.p, altered)[MASS]
                for obs in (v, r.half(v)):
                    for veto in (False, True):
                        total += 1
                        status, value, identified = self.book.estimate(obs, veto)
                        self.assertNotEqual(status, 'outside')
                        if status == 'edit':
                            self.assertEqual(identified, bits)
                            np.testing.assert_array_equal(value, target)
                            accepted += 1
        self.assertEqual(total, 2048)
        self.assertGreater(accepted, 0)

    def test_veto_passes_blends_unchanged(self):
        a, b, _ = self.book.geometry(False)
        for u, w in zip(a, b, strict=True):
            for alpha in [1/8, np.nextafter(.375, 0.), .5, 2/3, 7/8]:
                z = u + alpha*(w-u)
                for v in (z, r.half(z)):
                    self.assertTrue(r.central(self.book, v))
                    self.assertNotEqual(self.book.estimate(v, True)[0], 'edit')

    def test_invalid_mass(self):
        for x in [np.ones(32), np.ones(33, dtype='f2'), np.full(33, np.inf)]:
            with self.assertRaises(ValueError):
                self.book.estimate(x, True)

    def test_frozen(self):
        self.assertEqual(r.SEAL.read_bytes(), r.frozen(r.calibrate()[2]))
        data = json.loads(r.RESULTS.read_bytes())
        self.assertEqual(data['seal'], e.sha(r.SEAL.read_bytes()))
        self.assertEqual(data['tested'], len(r.ARMS) * r.WORLDS)
        for name, case in data['study'].items():
            self.assertEqual(len(case['leave_veto']), r.GROUPS)
            for method, row in case['rows'].items():
                self.assertEqual(row['own_states'], sum(row.get(k, 0) for k in
                    ('protect', 'outside', 'ambiguous', 'edit', 'none', 'veto')))
                if method in ('grid', 'veto') and name not in ('ramp', 'near', 'blend', 'invert'):
                    self.assertEqual(row.get('edit_wrong_target', 0), 0)
                if method == 'veto' and name in ('clean', 'ramp', 'blend'):
                    self.assertEqual(row.get('edit', 0), 0)
                    self.assertEqual(row['worst']['box'], [0, 0])


if __name__ == '__main__':
    unittest.main()
