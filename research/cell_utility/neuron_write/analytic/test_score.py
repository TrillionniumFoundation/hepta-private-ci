from unittest import TestCase,skipUnless
try:
    import torch
except ImportError:
    torch = None


@skipUnless(torch is not None,"requires Torch")
class EndToEnd(TestCase):
    def test_cost(self):
        from .score import cost,METHODS
        rows = [dict(lexical={"cpu_ms":1},adam={"cpu_ms":10},direction={"cpu_ms":6},prepare={"cpu_ms":2})]
        values = dict.fromkeys(METHODS,1)
        values.update(analytic=4,bisect=7,lexical=2,tokenize=3,trunk=10)
        r = cost(dict(banks=rows),values)
        self.assertTrue(r["faster_than_bisection"])
        self.assertFalse(r["faster_than_adam"])
        self.assertEqual(r["totals"]["project"],17)
        self.assertEqual(r["totals"]["analytic"],28)

    def test_thresholds(self):
        from .score import qualify
        a = dict(registered=dict(short=0,failed=0,hits=95,count=100),
                 rewrite=dict(short=0,failed=0,hits=75,count=100),
                 near=dict(short=0,failed=0,kept=95,count=100,sum_kl=.5))
        r = dict(analytic=a,adam=a)
        self.assertTrue(all(qualify(r).values()))
        a["near"]["sum_kl"] += .00001
        self.assertFalse(qualify(r)["near"])
        a["rewrite"]["short"] += 1
        self.assertFalse(qualify(r)["rewrite"])
