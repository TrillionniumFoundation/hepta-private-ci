from collections import Counter
from fractions import Fraction as F
from itertools import product
from unittest import TestCase
from ..direct_cancel_value.replay import q
from ..direct_cancel_read.task import Case
from .trees import catalogue,choose,bound,MASKS
from .training import Q,send_scores,observed,panel,tell


class Test(TestCase):
    def test_catalogue(self):
        codes = catalogue()
        self.assertEqual(len(codes),1890)
        self.assertEqual(codes[0][0][-1],(0,0,0,1,1,2,2))
        self.assertEqual(choose(codes,{i:0 for i in MASKS}),0)
        with self.assertRaises(ValueError):
            tell(1890,Counter())

    def test_robust_random(self):
        codes = catalogue()[::83]
        a = [F((x*11)%37-18,131) for x in range(128)]
        b = [F((x*13)%23-5,97) for x in range(128)]
        r = bound(codes,[a,b])
        samples = [[a[i]+b[j] for i,j in zip(c,d,strict=True)]
                   for (_,c),(_,d) in product(codes,repeat=2)]
        minima = list(map(min,samples))
        self.assertEqual(r["oracle"],q(max(minima)))
        self.assertEqual(r["expected_worst"],q(sum(minima)/len(samples)))
        self.assertEqual(r["fixed"]["worst"],q(min(sum(v)/len(samples) for v in zip(*samples,strict=True))))
        self.assertLess(r["expected_worst"],r["fixed"]["worst"])

    def test_rounding(self):
        bill = Counter()
        a = [{m:F(2*observed(i,m)+1,2*Q) for m in MASKS} for i in range(8)]
        wire,exact = send_scores(a,bill)
        self.assertEqual(exact[0]-wire[0],F(4,Q))
        self.assertEqual(bill["scores"],1260)
        a[2][2] += 1
        with self.assertRaises(ValueError):
            send_scores(a,Counter())

    def test_panel(self):
        key = ("A","2024-05-16")
        case = Case((key,),1,False,False,False)
        tasks = [[(b"",str(j),case,{key:"available"},"decline") for j in range(9)] for i in range(8)]
        row = panel(catalogue(),[{} for i in range(8)],tasks,[0]*8)
        self.assertEqual(row["diagnostics"]["dynamic"]["prefix"],dict(orders=144,fresh=16))
        self.assertEqual(sum(row["costs"]["static"].values()),2576+1260+98)
        self.assertEqual(sum(row["costs"]["dynamic"].values()),644+196+2*2576+1260+98)
        self.assertEqual(sum(row["costs"]["volume"].values()),196)
        self.assertEqual(set(row["indices"].values()),{0})