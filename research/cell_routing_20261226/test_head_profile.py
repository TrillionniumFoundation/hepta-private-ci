from dataclasses import replace
import unittest

import numpy as np

from head_fit import bounded,project
from head_profile import B,Q,Head,shared,rust_fixture,sha


class TestHead(unittest.TestCase):
    def setUp(self):
        self.m = Head("cell:demo",2,sha(b"public"),1,1,(-Q//2,0,0),(0,0,1),1).sealed()
        self.s = shared(2,self.m.encoder,(self.m.cell,),(1,),(3,))

    def test_source(self):
        info = rust_fixture()
        self.assertEqual(info["output"],(11,12,23,13))
        scores,(defer,_) = self.m.evaluate(self.s)
        self.assertEqual(scores,(-1,0,1))
        self.assertFalse(defer)

    def test_range(self):
        for kw in (dict(threshold=-1),dict(epoch=0),dict(inputs=0),dict(cell="bad id"),
                   dict(bias=(1,2)),dict(weights=(B+1,0,1)),dict(encoder=bytes(32))):
            with self.assertRaises(ValueError):
                replace(self.m,key=b"",**kw).sealed()
        with self.assertRaisesRegex(ValueError,"result range"):
            replace(self.m,bias=(-B,0,1),key=b"").sealed().evaluate(self.s)
        with self.assertRaisesRegex(ValueError,"uncertainty"):
            replace(self.m,bias=(0,0,-1),key=b"").sealed().evaluate(self.s)

    def test_identity(self):
        for kw in (dict(encoder=sha(b"changed")),dict(epoch=3),dict(features=(0,)),
                   dict(cells=("other",)),dict(cells=(self.m.cell,self.m.cell))):
            with self.assertRaises(ValueError):
                self.m.evaluate(replace(self.s,**kw))
        with self.assertRaisesRegex(ValueError,"parameters"):
            replace(self.m,threshold=2).evaluate(self.s)

    def test_box(self):
        rng = np.random.default_rng(852)
        x = np.column_stack([rng.integers(2,size=(300,7)),np.ones(300,int)])
        y = rng.integers(2,size=300)
        w,stats = bounded(x,y)
        cube = np.indices((2,)*7).reshape(7,-1).T
        v = cube@w[:-1]+w[-1]
        self.assertEqual((int(v.min()),int(v.max())),(stats["minimum"],stats["maximum"]))
        self.assertTrue(np.all((v>=0)&(v<=Q)))

    def test_projection(self):
        self.assertTrue(np.allclose(project(np.array([1.,-.75,0.])),[.375,-.125,0.]))
        self.assertTrue(np.allclose(project(np.array([0.,.1,.1])),[0.,.1,.1]))


if __name__=="__main__":
    unittest.main()
