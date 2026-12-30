from copy import deepcopy
import json
import unittest
import numpy as np
from . import plastic_port as p


class Plastic(unittest.TestCase):
    def test_proposal(self):
        t=np.zeros((4,8),np.int64)
        for row in p.historical():
            q=p.proposed(t,row)
            self.assertTrue(np.array_equal(q,p.make(t,row)))
            self.assertTrue((q>=t).all())
            t=q
        self.assertEqual(t.tolist(),json.loads((p.HERE/"order_results.json").read_bytes())["table"])
    def test_shadow(self):
        h=p.historical()
        t,stats=p.warm(h)
        self.assertEqual(stats["ece"],928571)
        self.assertEqual(stats["far"],1000000)
        gains=[]
        for i in range(14,46):
            q=p.proposed(t,h[i])
            a,b=p.values(t,q,h[:i+1],h[i+1])
            self.assertEqual(a[1]+a[2],1_000_000)
            self.assertEqual(a[4],b["bytes"]<<32)
            gains.append(b["next_gain"])
            t=q
        self.assertEqual([q for q in gains if q],[3,-3,-1,-4])
    def test_limits(self):
        t=np.zeros((4,8),np.int64)
        for bad in [[1]*9,[1]*7+[False],[-2]*8,[401]*8]:
            with self.assertRaises(ValueError):
                p.proposed(t,dict(context=1,loss=bad))
    def test_regression(self):
        file=p.HERE/"plastic_results.json"
        if not file.exists():
            self.skipTest("not yet committed")
        d=json.loads(file.read_bytes())
        p.verify(d)
        for k in ("before","choice","metric","bytes"):
            f=deepcopy(d)
            r=f["rows"][12]
            if k=="metric":
                r[k][0]^=1
            elif k=="before":
                r[k]="1"*64
            else:
                r[k]+=1
            with self.assertRaises(ValueError):
                p.verify(f)
