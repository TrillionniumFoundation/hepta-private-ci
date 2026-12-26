from unittest import TestCase

from . import evaluate as e


class Utility(TestCase):
    def test_boundaries(self):
        self.assertEqual(e.gain(0,1),e.F(1,300))
        self.assertEqual(e.gain(256,1),e.EXPENSIVE)
        self.assertTrue(e.gain(37,1)>0>e.gain(38,1))
        self.assertEqual(e.outcomes(512,e.F(2))[0],0)
        self.assertEqual(e.outcomes(512,e.F(2))[1],4096)
        self.assertRaises(ArithmeticError,e.outcomes,32,1)
        self.assertEqual(e.outcomes(0,5),(0,0,0,0))

    def test_pair(self):
        first = [1]*48+[0]*48
        second = [0]*48+[2]*48
        report = e.comparison(first,second,90)
        self.assertEqual(report["delta"],"-1/2")
        self.assertEqual(report["worse"],48)
        self.assertEqual(report["panels_up"],1)
        self.assertEqual(report["break_even"],"-1/180")

    def test_cost(self):
        self.assertEqual(e.traffic(e.r.LOCAL)["used"],0)
        self.assertEqual(e.traffic(e.r.MAIN)["required"],90)
        self.assertEqual(e.traffic(e.r.SHUFFLE)["required"],90)
        self.assertEqual(e.traffic("sorted_7")["required"],282)
        self.assertEqual(e.traffic("sorted_7")["used"],42)
