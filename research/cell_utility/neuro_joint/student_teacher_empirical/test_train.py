from unittest import TestCase

from . import train as t


class Samples(TestCase):
    def test_different(self):
        choices = set()
        for key in t.CONDITIONS:
            for panel in range(t.PANELS):
                profiles,order = t.setup("dev",key,panel)
                self.assertEqual(sorted(order),list(range(t.m.P)))
                if key==t.ONE:
                    self.assertEqual(len(set(profiles)),1)
                if key==t.HIDDEN:
                    self.assertEqual(len(set(profiles)),3)
                    for a,b in t.t.INTERVALS:
                        self.assertEqual(sum(a<=rate<b for rate,size in profiles),16)
                if key!=t.SIZES:
                    self.assertTrue(all(size==1 for _,size in profiles))
                choices.add(t.digest(profiles,order))
        self.assertEqual(len(choices),4*16)

    def test_seeds(self):
        for name in t.CONDITIONS:
            self.assertRaises(ArithmeticError,t.rng,"dev",name,t.PANELS,"x")
        self.assertRaises(ArithmeticError,t.rng,"dev","n/a",0,"x")
