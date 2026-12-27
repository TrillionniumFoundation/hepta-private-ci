import json
from pathlib import Path
import unittest

import numpy as np
import conditional_lock as lock
import conditional_eval as e


class CurrentOnly(unittest.TestCase):
    def test_boolean_menu(self):
        gen = np.random.default_rng(8293)
        tables = [gen.integers(-50,51,size=(40,7),dtype="i8") for _ in range(4)]
        for t in tables:
            t[0,:] = 1
        supported = np.array([True,False,True,False,False,True,True])
        actual = lock.candidates(*tables,supported)
        for i,(p,q,a,b) in enumerate(zip(*tables)):
            x,y,l,r = [int(v.argmax()) for v in (p,q,a,b)]
            for j,(mode,both,n,d) in enumerate(lock.RULES):
                allow = {"wait":False,"none":True,"either":y in (l,r),"both":l==r==y,
                         "lower":l==y,"upper":r==y}[mode]
                if both and not (supported[x] and supported[y]):
                    allow = False
                if d*(int(q[y])-int(q[x]))<n*(int(p[x])-int(p[y])):
                    allow = False
                self.assertEqual(actual[j,i],y if allow else x)

    def test_integer_cross_product(self):
        a = np.array([[2**61,0]],dtype="i8")
        b = a[:,::-1]
        d = lock.candidates(a,b,b,b,np.ones(2,dtype=bool))
        self.assertEqual(d[1:8,0].tolist(),[1,1,1,1,0,0,0])

    def test_agreement_requires_both(self):
        p = np.array([[2,1]],dtype="i8")
        q = p[:,::-1]
        allow = np.ones(2,dtype=bool)
        for left in (p,q):
            for right in (p,q):
                act = lock.candidates(p,q,left,right,allow)
                self.assertEqual(act[29,0],left is q and right is q)

    def test_altered_held_has_no_vote(self):
        t = e.expand(json.loads((lock.m.HOME/"conditional_eval.json").read_bytes())["tables"])
        for h in e.PANEL:
            before = e.policies(t)[0]["held"][h]
            changed = t.copy()
            changed[:,h] = 0
            self.assertEqual(before,e.policies(changed)[0]["held"][h])

    def test_saved(self):
        record = json.loads((Path(__file__).with_name("conditional_eval.json")).read_bytes())
        t = e.expand(record["tables"])
        for k,v in e.policies(t)[1].items():
            self.assertEqual(record[k],v)
        for k in e.PAIRS:
            self.assertTrue(np.all(t[e.address(k,0)]==0))
            self.assertTrue(np.array_equal(t[e.address(k,1)],t[k]))
        self.assertEqual(e.FIXED["agreement"],lock.RULES.index(("both",False,0,1)))
        for key,detail in record["details"].items():
            for dim in (6,10):
                pairs = [r for group in detail["edges"] for x,y,joint in group for r in joint[-dim:]]
                self.assertEqual([len(pairs),sum(e.w.single(a,b) for a,b in pairs),
                                  sum(b>a for a,b in pairs)],detail["compared"][str(dim)])


if __name__=="__main__":
    unittest.main()
