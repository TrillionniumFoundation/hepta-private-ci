from fractions import Fraction as F
import json
import unittest

import strict as s
from sensor import e, np


def bucket(points):
    return s.exact.Bucket().put(points, [F(1)] + [F(0)]*5)


def mix(a, b, ac, bc):
    t = s.exact.Table([[a.law(), b.law()], [ac.law(), bc.law()]])
    return t.pure(1)(F(1, 2)) - t.pure(0)(F(1, 2))


class Mixture(unittest.TestCase):
    def test_active_gain_and_exact_healthy_equality_can_lose(self):
        a = bucket({F(-1): F(1, 4), F(1): F(3, 4)})
        ac = bucket({F(3, 8): F(1)})
        b = bucket({F(-1): F(1)})
        t = s.exact.Table([[a.law(), b.law()], [ac.law(), b.law()]])
        self.assertEqual(t.pure(1)(0) - t.pure(0)(0), F(7, 32))
        self.assertEqual(mix(a, b, ac, b), -F(1, 16))
        c = s.certify({'active': (a, ac), 'protected': (b, b)}, {'active'})
        self.assertFalse(c['positive'])
        self.assertLessEqual(c['m'][0], -125000000000)

    def test_positive_bound(self):
        a = bucket({F(0): F(1)})
        ac = bucket({F(1, 8): F(1)})
        b = bucket({F(-1): F(1)})
        c = s.certify({'active': (a, ac), 'protected': (b, b)}, {'active'})
        self.assertTrue(c['positive'])
        self.assertEqual(mix(a, b, ac, b), F(1, 16))
        self.assertEqual(c['m'], [124999999999, 156250000001])
        with self.assertRaises(ValueError):
            s.certify({'active': (a, ac), 'protected': (b, a)}, {'active'})


class Strict(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p = e.worlds.sample(e.TRAIN, 1, 'protection')[0]
        p['read_delay'] = [2]*6
        p['reliability'] = [.6, .9]*3
        cls.book = s.StrictGrid(p, 6, (0, 2, 4), 'early')
        cls.retained = s.Codebook(p, 6, (0, 2, 4), 'retained')

    def test_all_supported_blends_no_change(self):
        for book, scale in ((self.book, 63/64), (self.retained, 1.)):
            u, v, _ = book.geometry(False)
            for a, b in zip(u, v, strict=True):
                for w in (0., 1/16, 7/8, np.nextafter(scale, 0.), scale):
                    z = a + w*(b-a)
                    for x in (z, s.r.half(z)):
                        self.assertTrue(s.plausible(book, x, scale))
                        self.assertNotEqual(self.book.repair(x)[0], 'edit')

    def test_frozen(self):
        self.assertEqual(s.SEAL.read_bytes(), s.frozen(s.r.calibrate()[2]))
        d = json.loads(s.RESULTS.read_bytes())
        self.assertEqual(d['seal'], e.sha(s.SEAL.read_bytes()))
        self.assertTrue(d['certificate']['protected'])
        self.assertEqual(d['tested'], len(s.ARMS) * s.WORLDS)
        self.assertEqual(len(d['certificate']['leave']), s.GROUPS)
        lower, upper = d['certificate']['all']['m']
        self.assertLessEqual(lower, upper)
        for case, rows in d['study'].items():
            doc = rows['rows']['strict']
            if case in s.PROTECTED:
                self.assertEqual(doc.get('edit', 0), 0)
                self.assertEqual(doc['worst']['box'], [0, 0])
            else:
                self.assertGreaterEqual(doc['worst']['box'][1], lower)
                self.assertEqual(doc.get('edit_wrong_target', 0), 0)
            self.assertEqual(doc['own_states'], sum(doc.get(k, 0) for k in (
                'protect', 'possible_intact_rate', 'possible_blend', 'outside', 'ambiguous', 'edit')))


if __name__ == '__main__':
    unittest.main()
