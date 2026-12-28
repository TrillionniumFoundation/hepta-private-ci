"""Small independent enumeration and consistency checks of the search over partitions."""
from itertools import combinations
import json
from pathlib import Path
import unittest

import numpy as np

from .auto import optimize, membership


def exhaustive(n):
    if n==0:
        yield ()
        return
    for base in exhaustive(n-1):
        yield base+((n-1,),)
        for i,g in enumerate(base):
            yield base[:i]+(g+(n-1,),)+base[i+1:]


class TestAutomatic(unittest.TestCase):
    def test_brute(self):
        rng = np.random.default_rng(6722)
        for n,count in enumerate([1,1,2,5,15,52,203,877]):
            if not n:
                continue
            parts = list(exhaustive(n))
            self.assertEqual(len(set(parts)),count)
            for weight in [rng.random((n,n)),rng.integers(1,4,size=(n,n)),np.ones((n,n))]:
                w = weight/weight.sum(axis=1,keepdims=True)
                def value(groups):
                    return sum(round((w[i,j]+w[j,i]-2/n)*1e12)
                               for g in groups for i,j in combinations(g,2))
                ranking = sorted([value(p) for p in parts],reverse=True)
                selected = min((p for p in parts if value(p)>=ranking[0]-1),
                               key=lambda p:tuple((len(g),g) for g in p))
                actual,info = optimize(w)
                self.assertEqual((actual,info["max_units"],info["achieved_units"]),
                                 (selected,ranking[0],value(selected)))
                self.assertEqual(info["runner_up_gap_units"],
                                 None if n==1 else ranking[0]-ranking[1])

    def test_tolerance(self):
        for units in (0,1,2):
            d = units/1e12
            found,info = optimize(np.array([[.5-d,.5+d],[.5,.5]]))
            self.assertEqual(found,((0,),(1,)) if units<=1 else ((0,1),))
            self.assertEqual(info["runner_up_gap_units"],units)
            self.assertEqual(info["achieved_units"],units if units==2 else 0)

    def test_ari(self):
        self.assertEqual(membership(((0,1,2),),[1,1,1])["ari"],1)
        self.assertEqual(membership(((0,),(1,2)),[1,1,1])["ari"],0)
        self.assertAlmostEqual(membership(((0,2),(1,3)),[1,1,0,0])["ari"],-.5)

    def test_input(self):
        for q in (np.eye(13),np.ones((3,2)),np.eye(0),np.array([[float("nan")]]),
                  np.array([[1.1,-.1],[0.,1.]]),np.array([[.2]])):
            with self.assertRaises(ValueError):
                optimize(q)

    def test_aggregates(self):
        def get(name):
            return json.loads(Path(__file__).with_name(name+"_results.json").read_bytes())
        b = get("group")
        a = get("auto")
        self.assertEqual(a["main"],a["prefix"]["57"])
        self.assertEqual(a["main"]["sizes"],[4]*3)
        self.assertEqual(sum(w["exact"] for w in a["orders"]),1)
        self.assertTrue(a["shifted"]["exact"])
        self.assertFalse(a["passes"])
        for name,s in a["subsets"].items():
            self.assertEqual(s["partition"]["exact"],"+" in name)
        for name,u in a["panels"].items():
            for key in ("self","group","linked","uniform"):
                for metric,val in u[key].items():
                    self.assertAlmostEqual(val,b["panels"][name][key][metric])
