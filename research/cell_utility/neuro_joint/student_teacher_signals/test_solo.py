from random import Random
from unittest import TestCase

from . import solo as s


class NoWire(TestCase):
    def test_local(self):
        r = s.a.r
        rng = Random(18)
        symbols = bytes(rng.choices(s.a.ALPHABET,(7,2,1,1,1),k=s.a.P*s.a.N))
        rows = r.simulate(symbols,[j//16 for j in s.a.ALL],list(s.a.ALL))["records"]
        for key in s.LOCAL:
            self.assertEqual(s.execute(key,symbols),rows[key])
        self.assertRaises(ArithmeticError,s.execute,r.MAIN,symbols)
