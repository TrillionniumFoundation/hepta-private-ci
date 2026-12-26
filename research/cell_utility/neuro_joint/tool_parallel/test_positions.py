"""Synthetic unseen combinations, deterministic ties and training lock consistency."""
from hashlib import sha256
import json
import unittest
import numpy as np
from . import slots as s


class PositionTest(unittest.TestCase):
    def test_combine_unseen_pair(self):
        # Independent informative bits for first and second method.
        z=np.array([[1,0,1,0],[1,0,0,1],[0,1,1,0]],dtype=float)
        labels=[(1,3),(1,4),(2,3)]
        head=s.train_positions(z,labels,4)
        self.assertEqual(s.predict(z,head),labels)
        self.assertEqual(s.predict(np.array([[0.,1.,0.,1.]]),head),[(2,4)])

    def test_length_limits_and_ties(self):
        x=np.eye(3)
        weights=[np.array([[2.,0.],[0.,0.],[0.,1.]]),np.array([[1.,1.],[0.,1.],[2.,2.]])]
        self.assertEqual(s.predict(x,weights),[(),None,None])
        self.assertEqual(s.predict(x,weights,[(1,2),(2,),()]),[None,(2,),()])

    def test_lock(self):
        path=s.HERE/"lock.json"
        if not path.exists():
            self.skipTest("not trained")
        value=json.loads(path.read_bytes())
        old=json.loads((s.fit.HERE/"lock.json").read_bytes())
        for file,h in value["sources"].items():
            self.assertEqual(h,sha256((s.HERE/file).read_bytes()).hexdigest())
        for key,plan in value["trials"].items():
            n=plan["label_counts"]
            self.assertEqual(sum(n),old["domains"][key]["archive"]["steps"])
            self.assertEqual(sum(n[2:]),old["domains"][key]["archive"]["parallel"])
            for model in plan["models"].values():
                self.assertEqual(len(model["weights"]),len(n))
                self.assertEqual(model["weights"][0]["scalars"],129*len(n))
