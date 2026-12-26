import itertools
import unittest
from fractions import Fraction

from ..direct_flight_period.policy import ORDER
from ..direct_flight_stream.state import DAYS
from .rule import NAMES, SHAMS, decide, permutations, proxy, verify


class Implicit(unittest.TestCase):
    def test_uniform_model(self):
        missed = {}
        for k in ORDER:
            n = sum(a < b and a//k == b//k for a, b in itertools.product(range(48), repeat=2))
            missed[k] = Fraction(7*n, 8*48**2)
            self.assertEqual(missed[k], Fraction(7*(k-1), 768))
        for h in range(385):
            expected = min(ORDER, key=lambda k: h*missed[k]+Fraction(70*48, 10000*k))
            self.assertEqual(proxy(h), expected)
        self.assertEqual(proxy(0), 48)
        self.assertEqual(proxy(384), 1)
        for h in (-1, 385):
            with self.assertRaises(ValueError):
                proxy(h)

    def test_prior_only(self):
        tables = [0]
        past = []
        for i, day in enumerate(DAYS):
            for name in NAMES:
                k = decide(name, day, past)
                verify(name, day, tables, k)
                if i == 0:
                    self.assertEqual(k, 4)
                if i > 0 and name in SHAMS+("lag",):
                    alternative = past[:-1]+[384-past[-1]]
                    self.assertEqual(k, decide(name, day, alternative))
            past.append((i*i) % 30)
            tables.append(tables[-1] ^ (2**past[-1]-1))

    def test_permutations(self):
        periods = (4, 2, 2, 4, 1, 8, 1)
        days = [{k: (k*i*i) % 11-i*k for k in ORDER} for i in range(7)]
        result = permutations(days, periods)
        values = [sum(day[k] for day, k in zip(days, (4,)+path, strict=True))
                  for path in set(itertools.permutations(periods[1:]))]
        self.assertEqual(dict(minimum=min(values), maximum=max(values),
                              numerator=sum(values), count=len(values)), result)
