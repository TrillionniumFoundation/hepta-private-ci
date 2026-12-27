"""Duplicated events, distinct owners, order invariance, and two CPU archives."""
import json
import os
from pathlib import Path
import unittest
import numpy as np
import menu_retract as r


def match(a,b):
    for doc in (a,b):
        for z in doc["runs"].values():
            e = z.pop("errors")
            if not all(0<=e[k]<1e-9 for k in ("weight","inverse")):
                return False
    return a==b


class Retract(unittest.TestCase):
    def test_owner(self):
        x = np.array([[1.,1.],[1.,1.],[0.,1.]])
        y = np.array([1,0,1])
        h = r.Head(x,y,2)
        h.event(0,[0,0,1],True)
        v = h.w.copy()
        h.event(1,[0],True)
        h.event(0,[0],False)
        h.event(0,[0],False)
        self.assertEqual(h.edits,2)
        np.testing.assert_array_equal(v,h.w)
        h.event(1,[0],False)
        self.assertEqual(h.edits,3)
        target,p = r.reference(x,y,2,np.array([False,True,False]))
        np.testing.assert_allclose(h.p,p,atol=1e-12)
        np.testing.assert_allclose(h.w,target,atol=1e-12)
        h.event(0,[1],False)
        np.testing.assert_allclose(h.w,0.,atol=1e-12)
        np.testing.assert_allclose(h.p,np.eye(2)/4,atol=1e-12)

    def test_many(self):
        rng = np.random.default_rng(947)
        x,y = rng.normal(size=(52,8)),rng.integers(0,6,52)
        h = r.Head(x,y,6)
        support = np.zeros((4,52),bool)
        for i in range(100):
            owner = int(rng.integers(0,4))
            rows = rng.integers(0,len(y),9)
            add = bool(i%3)
            h.event(owner,rows,add)
            support[owner,rows] = add
            w,p = r.reference(x,y,6,support.any(axis=0))
            np.testing.assert_allclose(h.w,w,atol=1e-11,rtol=0.)
            np.testing.assert_allclose(h.p,p,atol=1e-11,rtol=0.)

    def test_receipts(self):
        a,b = [json.loads((r.m.HOME/f"menu_retract_{k}.json").read_bytes()) for k in ("arm","x86")]
        self.assertTrue(match(a,b))
        self.assertFalse(a["production"] or a["settlement"])
        self.assertEqual([sum(z) for z in a["overlap"]],[712]*2)
        for out in a["runs"].values():
            self.assertEqual([out["checks"],out["exits"]],[216,108])
            self.assertEqual(len(out["by_state"]),8)

    @unittest.skipUnless(os.getenv("MENU183") and os.getenv("MENU191"),"two input sets")
    def test_rebuild(self):
        a = r.study(Path(os.environ["MENU183"]),Path(os.environ["MENU191"]))
        b = json.loads((r.m.HOME/"menu_retract_arm.json").read_bytes())
        self.assertTrue(match(a,b))
