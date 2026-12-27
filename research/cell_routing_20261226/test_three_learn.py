"""Training-scope, duplicate and leave-one-out checks before evaluating the three teachers."""
import unittest

import numpy as np

from ballot_inputs import digest
from open_stream import direct,select,targets
from three_learn import N,TEACHERS,compare,inputs,learning,union
from three_panel import choose,stamp


class Test(unittest.TestCase):
    def test_catalog(self):
        stamp()
        items,vocab,x = inputs()
        self.assertEqual((len(items),len(vocab),x.shape),(640,711,(640,712)))
        self.assertEqual(digest(vocab),"8c6336cf29990577b7804ae08963e413ac2165ff1d3827173a091e8691d78239")
        self.assertTrue(all(t[2] and len(t[2])<=2 for t in items[:N]))
        self.assertTrue(np.all(x[:,-1]==1))

    def test_calibration(self):
        prior = [10,5,20,-8]
        values = [2,1,5,4]
        self.assertEqual(choose(prior,values,"tool"),"ABCD")
        self.assertNotEqual(choose(prior,values,"double"),"ABCD")
        self.assertEqual(choose([0]*4,[-1,1,0,1],"raw"),"BD")
        self.assertEqual(choose([64]*4,[1]*4,"tool"),"")
        for j in range(4):
            v,b = list(values),list(prior)
            v[j] += 371
            b[j] += 64*371
            for arm in ("tool","double"):
                self.assertEqual(choose(b,v,arm),choose(prior,values,arm))
        # A common within-query shift leaves only the double rule unchanged in general.
        fixed = choose(prior,values,"double")
        self.assertEqual(choose(prior,[s+18 for s in values],"double"),fixed)
        with self.assertRaises(ValueError):
            choose(prior,[1.0]*4,"tool")

    def test_future(self):
        rng = np.random.default_rng(480)
        x = rng.normal(size=(640,22))
        v = [None]*N
        v[7] = "B"
        _,_,p,meta = learning(x,iter(v))
        self.assertEqual(meta["n"],1)
        self.assertEqual(p["early"][:8],[""]*8)
        self.assertEqual(p["early"][8],select(direct(x[[7]],targets("B")[None,:],x[8:9])[0]))
        v[93] = "AD"
        _,_,q,_ = learning(x,iter(v))
        self.assertEqual(q["early"][:94],p["early"][:94])

    def test_synthetic(self):
        items,vocab,x = inputs()
        logs = {k:[g if (i+j)%5<2 else None for i,(t,s,g) in enumerate(items[:N])]
                for j,k in enumerate(TEACHERS)}
        p,out = compare(items,vocab,x,logs)
        for mask in range(8):
            active = set(i for i in range(N) for j,k in enumerate(TEACHERS)
                         if (mask>>j&1) and logs[k][i])
            self.assertEqual(len(active),out["methods"][str(mask)]["n"])
        logs["s"][8] = "C"
        logs["q"][8] = "A"
        with self.assertRaises(ValueError):
            list(union(logs,7))
        with self.assertRaises(ValueError):
            list(union(logs,True))
