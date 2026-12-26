import json
import os
from statistics import median
import unittest

import numpy as np

from talk_compact import (MASK,MODES,equivalent,initialize,restore,solve,stats)
from talk_compact_run import run
from talk_data import HERE
from talk_design import D
from talk_fit import SEEDS


class Active(unittest.TestCase):
    def test_same_initialization(self):
        active = np.array([1,5,8,12])
        full,matched,small = [initialize(83,m,active) for m in MODES]
        for rng,p in (matched,small):
            np.testing.assert_array_equal(p[0],full[1][0])
            self.assertEqual(rng.bit_generator.state,full[0].bit_generator.state)
        np.testing.assert_array_equal(matched[1][1],full[1][1][:,active])
        np.testing.assert_allclose(matched[1][1]*np.sqrt(560/52),small[1][1])

    def test_singleton_removed(self):
        x = np.zeros((4,D))
        x[:,-1] = 1
        x[:,31] = [1,2,3,4]
        y = np.array([0,3,0,6])
        all_rows = stats(x,y,1)
        last = stats(x[3:],y[3:],1)
        w,active = restore(tuple(a-b for a,b in zip(all_rows,last)),1)
        np.testing.assert_array_equal(active,[0,3])
        np.testing.assert_allclose(w,solve(x[:3],y[:3],active))
        data = equivalent(x[:3],x,y[:3],y,active)
        self.assertEqual(data["outside"],1)
        self.assertEqual(data["discord"][0],0)
        self.assertFalse(solve(x[:3],y[:3],MASK)[:,6].any())

    def test_medians_and_stages(self):
        results = json.loads((HERE/"talk_compact.json").read_bytes())
        times = json.loads((HERE/"talk_compact_clock.json").read_bytes())
        original = json.loads((HERE/"talk_cover.json").read_bytes())
        for k,row in results.items():
            self.assertEqual(len(row["deletion"]),16)
            for m,runs in times[k]["trials"].items():
                self.assertEqual(len(runs),3)
                for c,value in times[k]["median"][m].items():
                    self.assertEqual(value,median(t[c] for t in runs))
            self.assertEqual(row["checks"]["whole"],row["checks"]["small"])
            self.assertEqual(row["eligible"],min(row["margin"])>=0)
            for seed in SEEDS:
                name = "full"+str(seed)
                r = row["metrics"][name]["8"]
                p = original["main"][k]["models"][name]
                self.assertEqual([r["exact"],r["cover"]],[p["exact"],p["budget"]["4"]["all"]])

    @unittest.skipUnless(os.getenv("TALK_CACHE"),"TALK_CACHE")
    def test_all(self):
        data,_ = run(os.environ["TALK_CACHE"])
        self.assertEqual(data,json.loads((HERE/"talk_compact.json").read_bytes()))
