from pathlib import Path
import json
import os
import unittest
import numpy as np
import menu_value as v


class ValueTest(unittest.TestCase):
    def test_rank_one(self):
        rng = np.random.default_rng(58)
        u = rng.normal(size=(10,4))
        gram = np.eye(4)*4+u.T@u
        rhs = rng.normal(size=(4,3))
        x = rng.normal(size=(70,4))
        labels = rng.integers(3,size=len(x))
        points = rng.normal(size=(6,4))
        record = v.compare(gram,rhs,x,labels,points)
        self.assertLess(v.verify(gram,rhs,x,labels,points,record),1e-12)
        record[-1][0,0] = -1
        self.assertRaises(ValueError,v.verify,gram,rhs,x,labels,points,record)

    def test_conditional(self):
        scores = {(0,0):2,(0,1):1,(1,0):-1}
        seq = [(0,1,1,1,1),(0,0,2,1,0),(1,0,0,2,0)]
        answer = lambda i,g:i==0
        self.assertEqual(v.received(seq,2,"decision",scores,answer),[[0,0,1],[1,0,0]])
        self.assertEqual(v.received(seq,1,"opposite",scores,answer),[[1,0,0]])

    def test_controls(self):
        j = json.loads((v.m.HOME/"menu_value.json").read_bytes())
        self.assertEqual(j["verified"]["comparisons"],1084*(55+472))
        self.assertEqual(j["verified"]["solved"],1084*56)
        self.assertLess(j["verified"]["max_error"],1e-10)
        self.assertFalse(j["passed"] or j["production"] or j["settlement"])
        for policy,r in j["results"].items():
            for n,s in r.items():
                self.assertEqual(sum(s["per_locale"]),s["correct"]-211)
                self.assertEqual(s["added"]-s["lost"],s["correct"]-211)
                self.assertLessEqual(s["asked"],int(n)*4)
        self.assertEqual(j["results"]["decision"]["32"]["correct"],194)
        self.assertEqual(j["results"]["dev"]["32"]["correct"],254)

    @unittest.skipUnless(os.getenv("MENU183"),"public tasks")
    def test_archive(self):
        j = json.loads((v.m.HOME/"menu_value.json").read_bytes())
        fresh = v.report(Path(os.environ["MENU183"]),verify_all=False)
        self.assertEqual(fresh["results"],j["results"])
        self.assertEqual(fresh["receipt"],j["receipt"])
        if os.getenv("VALUE186"):
            raw = Path(os.environ["VALUE186"]).read_bytes()
            self.assertEqual(v.sha256(raw).hexdigest(),j["receipt"])
