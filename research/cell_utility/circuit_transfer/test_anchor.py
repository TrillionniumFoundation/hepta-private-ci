import json
import os
from pathlib import Path
import unittest

import numpy as np

import anchor as a


class Binding(unittest.TestCase):
    def test_windows(self):
        line = "Cancel a flight. Keep A, cancel B.\nPick:"
        words = a.words(line)
        self.assertEqual([(j,l,n,w) for j,l,n,w,p in words],
                         [(0,0,1,"keep"),(0,1,1,"cancel"),(1,0,1,"cancel"),(1,0,2,"keep")])
        for j,l,n,w,p in words:
            self.assertTrue(line[:p].lower().endswith(w))
        self.assertEqual(a.encode(None,line,"words",None).shape,(2,1024))

    def test_gradient(self):
        rng = np.random.default_rng(7)
        x,y,w = rng.normal(size=(8,17)),rng.normal(size=8),rng.normal(size=17)
        for reg in a.LAMBDAS:
            direct = a.ridge(x,y,reg)
            val,grad = a.objective(x,y,direct,reg)
            self.assertLess(np.linalg.norm(grad),1.e-10)
            self.assertLessEqual(val,a.objective(x,y,a.adam(x,y,reg),reg)[0]+1.e-10)
            _,grad = a.objective(x,y,w,reg)
            for d in rng.normal(size=(3,17)):
                diff = (a.objective(x,y,w+1.e-5*d,reg)[0]-a.objective(x,y,w-1.e-5*d,reg)[0])/2.e-5
                self.assertAlmostEqual(diff,grad@d,places=6)

    def test_margin(self):
        scores = np.array([[.5,.5,0.],[1.,0.,0.],[.25,.5,.25],[.4,.2,.4]])
        np.testing.assert_equal(a.actions(scores,.25),[2,0,2,2])
        np.testing.assert_equal(a.actions(scores,0.),[2,0,1,2])
        np.testing.assert_equal(a.actions(scores,None),[2]*4)

    def test_choice(self):
        table = json.loads((a.HERE/"anchor_lock.json").read_bytes())
        self.assertFalse(table["fresh"])
        for methods in table["table"].values():
            for block in methods.values():
                rows = block["trials"]
                self.assertEqual(len(rows),24)
                def key(i):
                    t = rows[i]
                    h,w,u = t["counts"]
                    return (h-9*w-8*u,h-4*w-3*u,t["raw"],-(w+u),-t["reg"],-t["index"])
                self.assertEqual(max(range(24),key=key),block["pick"])

    @unittest.skipUnless(os.environ.get("TINY"),"public model required")
    def test_frozen(self):
        ref = json.loads((a.HERE/"anchor_lock.json").read_bytes())
        self.assertEqual(a.run(Path(os.environ["TINY"])),ref)
