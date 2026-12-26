from unittest import TestCase

import numpy as np

from ..direct_telecom.freeze import PRIMARY
from ..direct_process.test_process import sample
from ..direct_plane.replay import replay
from .study import BUDGETS,panel,partition
from .wire import affine,calibrate,cold,distribute


def fixture():
    result = {}
    for i in range(114):
        x = np.zeros(320,"<f4")
        x[[0,4,64]] = [1,i%2,1]
        result[f"{i:03}"] = [(j,[(x,int(i%3==0))]*(j+1),str(i)) for j in range(4)]
    return result


class Few(TestCase):
    def test_support(self):
        a = fixture()
        for n in BUDGETS:
            for reverse in (True,False):
                blocks,(x,y,ids),desc = partition(a,reverse,n)
                self.assertEqual(desc["owner"],[n//8*10]*8)
                self.assertEqual(desc["evaluation"]["ignored_episodes"],0)
                self.assertEqual(len(np.unique(ids)),50)
                self.assertEqual(sum(len(y) for _,y,_ in blocks),n*10)
                self.assertEqual(len(x),500)
                self.assertEqual(y[0],0)
        with self.assertRaises(ValueError):
            partition(a,False,7)

    def test_projection(self):
        self.assertTrue(np.array_equal(affine([.4,.5,.25,.2]),[.4,0.]))
        self.assertTrue(np.array_equal(affine([.5,.5,.5,.5]),[0.,1.]))
        self.assertTrue(np.array_equal(affine([.5,.5,.5,0.]),[.5,0.]))
        with self.assertRaises(ValueError):
            affine([.5,.5,.1,0.])

    def test_origin(self):
        blocks,_,_ = partition(fixture(),False,8)
        w = np.zeros(321)
        w[0] = .5
        task,bill = calibrate(blocks,"task")
        d,cost = calibrate(blocks,"shift",w)
        z,other = calibrate(blocks,"flipped",w)
        self.assertEqual(float(task[0]),3/8)
        self.assertEqual(d[0]+.5,task[0])
        self.assertEqual(d[0],-z[0])
        self.assertEqual(bill,cost)
        self.assertEqual(bill,other)
        self.assertEqual(sum(cost.values()),7*(28+28+21))
        self.assertEqual(sum(distribute(w)[1].values()),7*(20+321*8+21))

    def test_cold(self):
        waves = sample()
        data,_ = replay(waves,"plain")
        w,summary = cold(waves[0])
        self.assertEqual(summary["paid"],data["waves"][0]["fee"])
        self.assertEqual(summary["ledger"],data["waves"][0]["bill"])
        self.assertTrue(np.isfinite(w).all())

    def test_hidden_outcomes(self):
        a = fixture()
        w = np.zeros(321)
        w[0] = .6
        models = {"one":{PRIMARY:w}}
        x,_ = panel(a,False,8,models)
        for i in range(32,82):
            k = f"{i:03}"
            a[k] = [(t,[(q,1-r) for q,r in records],h) for t,records,h in a[k]]
        y,_ = panel(a,False,8,models)
        self.assertEqual(x["ledger"],y["ledger"])
        self.assertEqual(x["training"],y["training"])
        self.assertEqual(x["plain"],y["plain"])
        self.assertNotEqual(x["scores"],y["scores"])

    def test_clipped_reversal(self):
        p = np.array([0.,.2,.4,1.])
        y = np.array([0.,1.,1.,1.])
        b,s = affine([y.mean(),p.mean(),(p*p).mean(),(p*y).mean()])
        self.assertAlmostEqual(b,13/28)
        self.assertAlmostEqual(s,5/7)
        shift = p+(y-p).mean()
        a = b+s*p
        self.assertLess(np.mean((a-y)**2),np.mean((shift-y)**2))
        self.assertGreater(np.mean((np.clip(a,0.,1.)-y)**2),np.mean((np.clip(shift,0.,1.)-y)**2))
