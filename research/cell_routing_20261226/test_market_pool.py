from fractions import Fraction as F
from itertools import combinations_with_replacement
from collections import Counter
import json
import unittest

from market_pool import BASE,IDS,NAMES,ROOT,blend,budget,distribute,read,verify


class Pool(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.v,cls.f=read()
        cls.c=json.loads((ROOT/"market_pool_basis.json").read_bytes())
        cls.z=verify(cls.c)

    def test_thresholds(self):
        d=self.v[BASE]
        self.assertEqual(d[9],4)
        self.assertEqual(d[11]-d[3],0)
        self.assertEqual(d[13]-d[12],2)
        self.assertEqual(budget(d),-2)
        for k,r in (("dev",F(1,7)),("t_new",F(1,6)),("v_new",F(2,29)),
                    ("v_seen",F(1,4)),("fourth_new",F(1,12)),("fourth_seen",F(2,7))):
            self.assertEqual(r*budget(self.v[k]),2)
            tiny=F(1,10**22)
            for offset in (-tiny,F(),tiny):
                amounts={BASE:1,k:r+offset}
                pay=distribute(self.v,self.f,self.z,amounts)
                self.assertEqual(F(pay["loss"]),max(0,-offset/r))
                self.assertEqual(F(pay["floor"]),self.f[k]*(r+offset))

    def test_fixed_prices_even_by_state_cannot_implement_both_zero_loss_mixes(self):
        high,_=blend(self.v,self.f,{"t_new":1,BASE:6})
        low,_=blend(self.v,self.f,{"fourth_new":1,BASE:12})
        self.assertEqual(budget(high),0)
        self.assertEqual(budget(low),0)
        upper=(high[11]-high[3])/6
        lower=F(self.v[BASE][9])-(low[13]-low[12])/12
        self.assertEqual((upper,lower),(F(1,2),F(3,4)))
        self.assertGreater(lower,upper)

    def test_integer_mixtures(self):
        n=0
        for size in range(6):
            for labels in combinations_with_replacement(NAMES,size):
                amounts=Counter(labels)
                w,h=blend(self.v,self.f,amounts)
                q=distribute(self.v,self.f,self.z,amounts)
                self.assertEqual(F(q["loss"]),max(0,-budget(w)/2))
                self.assertEqual(F(q["floor"]),h)
                n+=1
        self.assertEqual(n,792)

    def test_failures(self):
        for mix in ({BASE:-1},{"unknown":1},{BASE:0.25},{BASE:True}):
            with self.assertRaises(ValueError):
                distribute(self.v,self.f,self.z,mix)
        altered={k:list(t) for k,t in self.c.items()}
        altered[BASE][IDS.index((9,8))]="9"
        with self.assertRaises(ValueError):
            verify(altered)
        with self.assertRaises(ValueError):
            verify({k:v for k,v in self.c.items() if k!="dev+t_seen"})


if __name__=="__main__":
    unittest.main()
