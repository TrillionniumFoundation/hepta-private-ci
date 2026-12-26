from collections import Counter
from fractions import Fraction as Q
from random import Random
import unittest

from mixture_bound import Law, bound, merge, changes_at_crossings


class Mixtures(unittest.TestCase):
    def test_one(self):
        row = Law(((-3,18), (1,2)), 21)
        self.assertEqual(row.j(), Q(26,100)-Q(1,40)-Q(21,2000))
        self.assertEqual(bound([row], [row])["worst"], '0')
        self.assertEqual(changes_at_crossings([row]), [])

    def test_mixture(self):
        one = Law(((-10, 1),),1)
        a = Law(((-10,18),(0,1),(30,1)),20)
        b = Law(((-10,18),(20,2)),20)
        d = bound([a,one], [b,one])
        self.assertEqual((d['endpoint'], d['worst'], d['witness']), ('0','-3/20',[[0,1],[1,20]]))
        self.assertEqual(d["pooled"], '1/6')
        self.assertEqual(merge([a,one],[1,20]).j(),Q(49,100))

    def test_bad(self):
        for bins in ((), ((1,1),(1,5)), ((2,2),(1,3)), ((1,True),), ((1,0),)):
            with self.assertRaises(ValueError):
                Law(bins, 10)
        with self.assertRaises(ValueError):
            bound([Law(((0,1),), 1)],[Law(((0,2),), 2)])
        with self.assertRaises(ValueError):
            merge([Law(((0,1),), 1)],[0])

    def test_grid(self):
        prng = Random(41831)
        for _ in range(12):
            def sample(n):
                bins = tuple(sorted(Counter(prng.choices(range(-5, 4), k=n)).items()))
                return Law(bins, prng.randint(n, 5*n))
            a, b = [[sample(n) for n in (5, 26, 30)] for _ in range(2)]
            worst = Q(bound(a,b)["worst"])
            for i in range(1,14):
                for j in range(1,16-i):
                    w = [i,j,16-i-j]
                    self.assertGreaterEqual(merge(b,w).j()-merge(a,w).j(), worst)


if __name__ == "__main__":
    unittest.main()
