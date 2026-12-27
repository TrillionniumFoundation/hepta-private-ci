"""Use the paired decisions to distinguish switching costs from within-branch response changes."""
from copy import deepcopy
from itertools import product
import unittest

from route_measure import ARMS,compare,paths
from route_panel import read,stamp
from route_policy import choose


class Tests(unittest.TestCase):
    def test_decisions(self):
        self.assertEqual(stamp(),read("route_inputs.json"))
        for i in range(101):
            self.assertEqual(choose(i,43),int(i<=42))
            self.assertEqual(choose(i,0),0)
            self.assertEqual(choose(i,101),1)
        with self.assertRaises(ValueError):
            choose(True,43)

    def test_decomposition(self):
        for x,y,z,w,a,b in product((0,1),repeat=6):
            base,noisy = [[x],[y]],[[z],[w]]
            delta,model,policy = paths(base,noisy,a,b)
            self.assertEqual(delta[0]*2,model[0]+policy[0])
            self.assertEqual(delta[0],(z,w)[b]-(x,y)[a])
            if a==b:
                self.assertEqual(policy,[0])
            if x==z and y==w:
                self.assertEqual(model,[0])

    def test_all(self):
        actions = read("route_actions.json")
        profile = read("route_profile.json")
        _,_,summary = compare(actions,profile)
        observed = read("paired_receipts.json")
        for group in ("baseline","context"):
            for key in ARMS:
                row = observed[group]["routes"][key]
                self.assertEqual(row.pop("sdk"),[512,*row["total"][4:6]])
        self.assertEqual(observed,summary)
        self.assertTrue(summary["baseline"]["pass_gate"])
        self.assertFalse(summary["context"]["pass_gate"] or summary["clear"])
        self.assertEqual(summary["pairs"]["transition"],[[128,0],[0,384]])
        self.assertEqual(summary["pairs"]["changed_action"],[403,0])
        self.assertEqual(summary["pairs"]["twice_route"],[0]*7)

    def test_stale(self):
        actions = read("route_actions.json")
        profile = read("route_profile.json")
        altered = deepcopy(actions)
        altered["raw_23"][0] ^= 1
        with self.assertRaises(ValueError):
            compare(altered,profile)
        profile["calls"] += 1
        with self.assertRaises(ValueError):
            compare(actions,profile)
