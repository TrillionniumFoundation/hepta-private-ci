"""Parallel action order, multiset multiplicity and cross-teacher task resampling."""
from hashlib import sha256
import json
import unittest
import numpy as np

from . import measure as m


class ParallelTest(unittest.TestCase):
    def test_unordered_keeps_count(self):
        labels=[(1,1),(1,2),(2,1,2),(),(3,)]
        actual=[(1,1),(2,1),(1,1,2),(1,2),None]
        tasks=np.array(["a","a","a","b","b"])
        data=m.records.Archive([],None,labels,np.array(["a","b"]),tasks,np.array([0,0,0,1,1]),
                               np.array([True,True]),np.array([True,True]),0,0)
        gates=m.support(labels,[(),(1,),(2,),(3,)],2)
        report,_=m.summary(data,actual,gates)
        self.assertEqual(report["parallel"],1)
        self.assertEqual(report["unordered"],2)
        self.assertEqual(report["repeated"],1)
        self.assertEqual(report["unseen"],1)
        self.assertEqual(report["false"],1)
        self.assertEqual(gates[-1]["over_cap"],1)

    def test_empty_draws(self):
        task=np.array(["a","a","b","b","a"])
        par=np.array([True,False,False,False,False])
        baseline=np.zeros((5,3),dtype=bool)
        values={k:baseline for k in m.REFERENCE}
        model=baseline.copy()
        model[0,:2]=True
        values["hepta_pos"]=model
        result=m.fold(task,par,values)
        self.assertEqual(result["tasks"],2)
        self.assertEqual(result["tasks_with_parallel"],1)
        self.assertAlmostEqual(result["tests"]["hepta"]["macro"],1/6)
        self.assertGreater(result["empty_bootstrap"],0)
        self.assertTrue(result["passes"])
        model[3,2]=True
        self.assertFalse(m.fold(task,par,values)["passes"])

    def test_held(self):
        path=m.HERE/"results.json"
        if not path.exists():
            self.skipTest("no evaluation yet")
        result=json.loads(path.read_bytes())
        for file,h in result["sources"].items():
            self.assertEqual(sha256((m.HERE/file).read_bytes()).hexdigest(),h)
        for name,doc in result["domains"].items():
            stats=doc["paired"]
            self.assertEqual(stats["tasks"],17 if name=="airline" else 38)
            self.assertEqual(stats["support"],sum(p["archive"]["parallel"] for p in doc["panels"].values()))
            for k,r in stats["metrics"].items():
                for field in ("parallel","false"):
                    self.assertEqual(r[field],sum(p["results"][k][field] for p in doc["panels"].values()))
                for p in doc["panels"].values():
                    arm=p["results"][k]
                    self.assertEqual(arm["declared"],arm["detected"]+arm["false"])
                    self.assertLessEqual(arm["parallel"],p["archive"]["parallel"])
                    self.assertLessEqual(arm["parallel"],arm["unordered"])
                    if k in m.fit.ARMS:
                        self.assertEqual(arm["unseen"],0)
                    if k.endswith("_pos"):
                        self.assertGreaterEqual(p["results"][k.replace("_pos","_known")]["parallel"],
                                                arm["parallel"])
            for k,test in stats["tests"].items():
                base=stats["metrics"][k]
                predicted=stats["metrics"]["hepta_pos"]
                self.assertEqual(test["parallel"],predicted["parallel"]-base["parallel"])
                self.assertEqual(test["false"],predicted["false"]-base["false"])
                self.assertAlmostEqual(test["macro"],predicted["macro"]-base["macro"])
            t=stats["tests"]["hepta"]
            self.assertEqual(stats["passes"],t["parallel"]>0 and t["false"]<=0 and t["macro"]>=0)
        self.assertEqual(result["passes"],all(v["paired"]["passes"] for v in result["domains"].values()))
