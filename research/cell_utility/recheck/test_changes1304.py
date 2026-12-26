from fractions import Fraction as F
import json
import unittest

from .changes1304 import HERE
from .support1304 import certain, exact, pairs, support


class Checks(unittest.TestCase):
    def test_shared_threshold(self):
        parent = (F(-3),F(0))+(F(1),)*38
        child = (F(-2),)*2+(F(1),)*38
        self.assertEqual(exact(child,1)-exact(parent,1),-F(3,20))
        self.assertEqual(support(child[:20],1,F(2))-support(parent[:20],1,F(2)),F(1,5))

    def test_all_thresholds(self):
        graph = ((F(1),)*38+(F(-2),)*2,None)
        arms = [((F(),)*20,(F(1),)*15+(F(-1),)*5),((F(-1,2),)*20,(F(1,2),)*20)]
        observed,extra = pairs(graph,arms)
        self.assertEqual(observed,dict(policy_pairs=64,safe_pairs=38,strict_safe_pairs=18))
        self.assertEqual((extra["positive"],extra["additional"]),(21,1))

    def test_old_reach(self):
        self.assertEqual(exact(certain(0),1),F(-1,100))
        self.assertEqual(exact(certain(-1),2),F(-127,100))
        self.assertEqual(support(certain(1),2,F())-support(certain(0),1,F()),F(99,100))

    def test_two_snapshots(self):
        r = json.loads((HERE/"changes1304.json").read_bytes())
        self.assertEqual((len(r["hepta"]),len(r["chain"])),(10,3))
        self.assertEqual(sum(x.get("read",0) for x in r["hepta"].values()),565)
        self.assertEqual(r["bounds"]["hindsight"],[[4,191,12,1],[2,180,11,2]])
        self.assertEqual(r["projection"]["boundary"],dict(c32=61,c64=0,python=0,count=64))
        self.assertEqual(r["projected"]["16"],dict(columns=232,models=16,bytes=7888))
