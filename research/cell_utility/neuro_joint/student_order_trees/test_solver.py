from copy import deepcopy
from fractions import Fraction as F
from itertools import product
import json
import unittest
from unittest.mock import patch

from . import frontier as f, solver as s, train

m = s.m


class Joint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = json.loads((train.HERE/"lock.json").read_bytes())
        cls.menus, _ = f.frontiers(cls.lock["bank"])

    def test_reconstruct_without_simplex_or_risk_search(self):
        with patch.object(s,"simplex",side_effect=AssertionError), \
                patch.object(m.opt,"worst",side_effect=AssertionError):
            self.assertEqual(train.build(self.lock), self.lock)

    def test_all_surviving_events(self):
        labels = m.inventory()[1]
        n = 0
        for i,c in product(range(3),m.CUES):
            rows,_,_ = f.enumerate_trees(labels[i],c)
            for row in rows:
                self.assertEqual(row.events, f.event_vector(row.tree,labels[i]))
            n += len(rows)
        self.assertEqual(n,20629)

    def test_stored_menu_by_order(self):
        for counts, cue in m.contexts():
            item = self.lock["certificates"][m.code(counts,cue)]
            outputs = {}
            total = -F(4,50)-(1+m.R)/10
            for key, mix in item["mix"].items():
                i = int(key)
                self.assertEqual(sum(F(x) for _,x in mix),1)
                for j,x in mix:
                    p = self.menus[i,cue][j]
                    total += F(x)*F(counts[i],sum(counts))*p.net
                    for g,v in enumerate(p.risks):
                        outputs[i,g] = outputs.get((i,g),F(0)) + F(x)*v
            self.assertEqual(total,F(item["lower"]))
            ids = [i for i,n in enumerate(counts) for _ in range(n)]
            worst = max(m.P*outputs[i,g]+m.E*outputs[j,g+4]
                        for a,i in enumerate(ids) for b,j in enumerate(ids) if a!=b for g in m.GOALS)
            self.assertEqual(worst,F(item["worst"]))
            self.assertLessEqual(worst,m.s.LIMIT)

    def test_strict_and_tamper(self):
        key = "2,0,0,1"
        problem = s.build((2,0,0),1,self.menus)
        item = self.lock["certificates"][key]
        self.assertEqual(item["lower"], "2569/45000")
        for field, val in (("primal",[[3,"1"]]),("dual",[]),("mix",{})):
            altered = deepcopy(item)
            altered[field] = val
            with self.assertRaises(ArithmeticError):
                s.proof(problem,altered)
