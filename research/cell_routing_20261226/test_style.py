from copy import deepcopy
import unittest

import numpy as np

from style_stage import maps,translate
from style_eval import contrasts,combine,ARMS
from method_data import NONE


def directory(tag):
    return [dict(service_name=tag+str(j),slots=[dict(name=tag+k) for k in "abc"],
                 intents=[dict(name=tag+t,is_transactional=t=="y",
                               required_slots=[tag+"a"],optional_slots={tag+"b":"x"},
                               result_slots=[tag+"c"]) for t in "xy"]) for j in range(3)]


class Style(unittest.TestCase):
    def test_bijection(self):
        a,b = directory("first"),directory("other")
        n,k = maps(a,b)
        self.assertEqual(n["first1","firstx"],("other1","otherx"))
        self.assertEqual(k["first0"][1]["firsta"],"othera")
        for key in ["required_slots","optional_slots","result_slots","is_transactional"]:
            q = deepcopy(b)
            q[0]["intents"][0][key] = True if key=="is_transactional" else []
            with self.assertRaises(ValueError):
                maps(a,q)
        b[1]["intents"][0]["name"] = b[1]["intents"][1]["name"]
        with self.assertRaises(ValueError):
            maps(a,b)

    def test_restore(self):
        p = np.array([3,1,2,0,4])
        v = np.array([0,1,2,3,4,NONE,3,0,1,NONE])
        np.testing.assert_array_equal(translate(np.argsort(p),translate(p,v)),v)
        with self.assertRaises(ValueError):
            translate(p,np.array([-2]))

    def test_paired_units(self):
        y = np.array([[1,1,0,0],[1,1,0,1],[1,0,0,0],[1,0,0,1],[1,0,1,0],[1,1,1,1]],bool)
        a = contrasts(y)
        self.assertEqual(a["intersection"],1)
        self.assertEqual(a["union"],4)
        self.assertEqual(a["mean_change"],"2/5")
        self.assertEqual(sum(a["successes"]),4)

    def test_stability(self):
        g = np.array([False,True,True,False])
        arms = {j:[{k:v for k in ARMS} for v in
                    [np.array([-1,0,j,-1]),np.array([True,j==0]),np.array([False,j>1,False,False])]]
                for j in range(6)}
        q = combine(arms,g)
        for v in q.values():
            self.assertEqual((v["same_decision"],v["same_when_called"],v["same_read"]),(3,1,3))
