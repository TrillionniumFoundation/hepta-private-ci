import json
from pathlib import Path
import unittest
import numpy as np
from .integer import exact,path,gates


class IntegerProtection(unittest.TestCase):
    def test_exact_and_unseen(self):
        a = np.eye(65,dtype=np.int64)[:63]
        q = np.vstack((a[0],a[1]+a[0],np.ones(65,dtype=np.int64)))
        m,den = exact(a)
        self.assertEqual(den,[1,1])
        self.assertTrue((a@m==0).all())
        t = gates(q,True,a,m)
        self.assertEqual(t["span"].tolist(),[False,False,True])
        self.assertEqual(t["membership"].tolist(),[False,True,True])
        parent = np.full((65,2),123)
        x = np.ones((3,65))
        y = np.array([[0.,1.],[0.,1.],[1.,0.]])
        heads,info = path(a,parent,[(x,y)],m,q)
        self.assertFalse((a@(heads[1]-parent)).any())
        self.assertTrue((q@(heads[1]-parent)).any())
        self.assertLessEqual(2*info["prefixes"][0]["error"],info["twice_sample"])

    def test_rational(self):
        a = np.eye(65,dtype=np.int64)[:64]
        a[:3,:3] = [[1,1,0],[1,0,1],[0,1,1]]
        a[0,-1] = 1
        m,d = exact(a)
        self.assertEqual(d,[2])
        self.assertFalse((a@m).any())
        with self.assertRaises(ValueError):
            exact(a*2)

    def test_anchor_evidence(self):
        x = json.loads(Path(__file__).with_name("integer_results.json").read_bytes())
        self.assertEqual({k for k,v in x["checks"].items() if v},{"span","known"})
        self.assertEqual(x["matched"]["opposite"],53)
        self.assertEqual(len(x["exact"]["prefixes"]),76)
        for p in x["exact"]["prefixes"]:
            self.assertLessEqual(p["error"]*2,x["exact"]["twice_sample"]+1e-7)
        self.assertEqual(x["summary"]["retail"]["scores"]["span"]["soft_routes"],0)
