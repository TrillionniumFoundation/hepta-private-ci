import unittest
import numpy as np

from circuit_bid import compete,choose,decision
from reserve_gate import change,counts,indicators


class Test(unittest.TestCase):
    def test_ties_and_missing(self):
        bids=np.array([[.1,.2,.2],[.3,.2,.1],[.1,.6,.7]])
        ok,v=compete(bids)
        self.assertEqual(ok.tolist(),[[False]*3,[True,False,False],[False,False,True]])
        np.testing.assert_allclose(v["discount"][ok],[.2,.4])
        np.testing.assert_allclose(v["margin"][ok],[.1,.1])
        with self.assertRaises(ValueError):
            compete(bids*np.nan)
        with self.assertRaises(ValueError):
            compete(bids[:,:1])
        self.assertFalse(decision(ok[:,0],bids[:,0],None).any())

    def test_all_tied_thresholds(self):
        r=np.random.default_rng(992)
        for _ in range(240):
            y=r.integers(-2,4,22)
            actions={k:r.integers(0,4,len(y)) for k in ("adaptive","bp")}
            old=r.random(len(y))<.67
            allow=r.random(len(y))<r.uniform()
            values=r.integers(-5,6,len(y)).astype(float)
            rows=indicators(y,actions)
            ref=counts(rows,old)
            choices=[]
            for val in [None,*set(values[allow])]:
                mask=np.zeros_like(old) if val is None else allow&(values>=val)
                d=change(ref,counts(rows,mask))
                if max(d[k] for k in d if not k.endswith("hit"))<=0:
                    a,b=d["adaptive_hit"],d["bp_hit"]
                    choices.append(((min(a,b),a+b,-d["unknown"],-d["other"],
                                     -d["adaptive_miss"]-d["bp_miss"],-mask.sum()),val))
            self.assertEqual(choose(rows,old,allow,values),max(choices)[1])
