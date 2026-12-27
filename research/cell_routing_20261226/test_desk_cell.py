"""Feedback is observable. Unlabelled fitting never sees later outcomes."""
from pathlib import Path
import json
import unittest

import numpy as np

from desk_adjust import adjust
from desk_cell import collect,design,direct,spread
from desk_evidence import rollout
from desk_panel import ACTION,episodes
from desk_trace import trace
from desk_trial import ORDER,accepted,freeze,streams
from desk_witness import divide

BASE = Path(__file__).resolve().parent


class Routing(unittest.TestCase):
    def test_not_visible(self):
        raw = [[0,2,-1,0,-3] for i in range(480)]
        for method in ("center","rank"):
            self.assertEqual(adjust(raw,method),[0]*480)
            second = [r[:] for r in raw]
            second[-1][2] = 2
            self.assertEqual(adjust(second,method),[0]*479+[2])
            second[236][0] = 1
            with self.assertRaises(ValueError):
                adjust(second,method)

    def test_direct(self):
        observations = [([0,1],[0,1]),([1,2],[1,3]),None]
        cnt,ans = collect(observations)
        a = np.random.default_rng(570).normal(size=(240,5))
        x = a[[0,1,1,2]]
        y = np.eye(5)[[0,1,1,3]]
        expected = a@np.linalg.solve(x.T@x+4*np.eye(5),x.T@y)
        np.testing.assert_allclose(direct(a,cnt,ans),expected,atol=1e-12)
        with self.assertRaises(ValueError):
            collect(observations+[([2],[4])])

    def test_future_label(self):
        a,b,_,_ = design()
        x = [None]*768
        y = x[:]
        y[350] = ([0,2],[4,1])
        left,u = spread(a,b,x,ORDER)
        right,v = spread(a,b,y,ORDER)
        self.assertTrue(all(np.array_equal(t[2],s[2]) for t,s in zip(left[:351],right[:351],strict=True)))
        self.assertFalse(np.array_equal(left[351][2],right[351][2]))
        self.assertEqual(u["ties"],4)
        self.assertLess(v["gap"],1e-9)

    def test_witness(self):
        path = next(episodes("novel"))
        other = ACTION.copy()
        other[path[-1]] = 0
        first = trace(ACTION,path)
        self.assertEqual(rollout(path,ACTION),first)
        self.assertEqual(rollout(path,other),trace(other,path))
        self.assertEqual(divide([0,1],[ACTION,other],first[0],first[1]),([0],[1]))
        self.assertEqual(divide([0,1],[ACTION,other],first[0][:-1],first[1][:-1]),([0,1],[]))

    def test_rebuild(self):
        paths = list(episodes("train"))
        matrices = design()
        for mode in ("raw","center","rank"):
            flags,table = streams(BASE,mode)
            data = list(accepted(paths,flags,table,"7"))
            p,r,t = freeze(matrices,paths,data,True)
            for key,actual in (("counts",r),("policies",p),("learning",t)):
                doc = json.loads((BASE/f"desk_{mode}_{key}.json").read_bytes())
                expected = (doc["models"] if key=="learning" else doc)["7"]
                if key=="learning":
                    actual.pop("ns")
                    expected.pop("ns")
                    for trial in [actual,expected]:
                        for v in trial["learning"].values():
                            self.assertLess(v.pop("gap"),1e-9)
                self.assertEqual(actual,expected)


if __name__=="__main__":
    unittest.main()
