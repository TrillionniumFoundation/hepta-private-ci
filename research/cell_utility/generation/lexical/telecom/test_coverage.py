import unittest
from types import SimpleNamespace

import numpy as np

from .coverage import calculate


class Feasibility(unittest.TestCase):
    def test_exhaustive(self):
        from itertools import product
        rows = [SimpleNamespace(state=(x,),trial=t,task=g,action=a)
                for x,t,g,a in [(1,0,0,()),(1,0,0,("a",)),(1,1,0,("a",)),
                                (2,2,1,("a","a")),(3,3,1,("b",))]]
        data = np.zeros((4,5),int)
        observed = [(),("a",)]
        report = calculate(rows,data,observed)
        for k,catalog in (("observed",observed),("recombined",observed+[("a","a")]),
                          ("any",observed+[("a","a"),("b",)])):
            metrics = []
            for mapping in product(catalog,repeat=3):
                hits = np.array([r.action==mapping[r.state[0]-1] for r in rows])
                metrics.append([hits.sum(),.5*(hits[:3].mean()+hits[3:].mean())])
            best = np.max(metrics,axis=0)
            self.assertEqual(report[k]["exact_state_bound"],best[0])
            self.assertAlmostEqual(report[k]["exact_state_macro"],best[1])
        self.assertEqual(report["observed"]["trials"],2)
        self.assertEqual(report["observed"]["trials_without_conflict"],1)
        self.assertEqual(report["recombined"]["trials"],3)
        self.assertEqual(report["any"]["tasks_without_conflict"],1)
        self.assertEqual(report["missing_combination"],1)
        self.assertEqual(report["novel_method"],1)
