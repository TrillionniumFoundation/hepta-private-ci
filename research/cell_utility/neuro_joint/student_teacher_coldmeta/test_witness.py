from unittest import TestCase

from . import witness as m


class Check(TestCase):
    def test_null(self):
        result=m.charge(m.one(1),m.one(2),m.one(2))
        self.assertEqual(result["randomized"],"0")
        self.assertEqual(result["deterministic"],0)

    def test_different(self):
        self.assertGreater(m.witness()["deterministic"],0)

    def test_invalid_coordinate(self):
        for i in (0,m.w.N):
            with self.assertRaises(ArithmeticError):
                m.one(i)
