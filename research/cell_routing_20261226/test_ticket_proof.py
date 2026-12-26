from itertools import product
import os
import unittest

import numpy as np

from ticket_env import (Action, Goal, View, STATES, STOP, LIST, GET, EDIT,
                        RESOLVE, CLOSE, runtime)
from ticket_fit import action, demonstrate, table, ridge, subsets
from ticket_proof import certificate, types, next_required


class Negative(unittest.TestCase):
    def test_no_witness(self):
        report = certificate(np.zeros(64,dtype=np.int64))
        self.assertFalse(report["strict"])
        self.assertEqual(report["min_ticks"],[0,0,0])


@unittest.skipUnless(os.getenv("TICKET_API"),"public simulator")
class Pair(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        api = runtime(os.environ["TICKET_API"])
        buckets = demonstrate(api)
        pieces = [table([r for t in group for r in t]) for group in buckets]
        cls.masks = subsets(pieces)
        cls.w = ridge(sum(pieces))

    def test_members(self):
        self.assertEqual([m for m,w in self.masks.items() if certificate(w)["strict"]],[9,11,15])

    def test_small_box(self):
        bound = (min(certificate(self.w)["min_ticks"])-1)//18
        self.assertGreater(bound,0)
        for sign in (1,-1):
            self.assertTrue(certificate(self.w+sign*bound)["strict"])

    def test_two_objects(self):
        valid = [(g,old,eq,False) for g,old,eq in types()]
        valid += [(g,old,eq,True) for g,old,eq in types()
                  if next_required(g,old,eq) in (EDIT,RESOLVE,CLOSE)]
        for a,b,failed in product(valid,valid,(False,True)):
            cases = a,b
            goals = tuple(Goal(str(j),"test",1,STATES[c[0]],"done") for j,c in enumerate(cases))
            v = View(goals)
            v.loaded = True
            v.failure = failed
            ok = set()
            for j,(g,old,eq,dirty) in enumerate(cases):
                if old>=0:
                    v.known[str(j)] = dict(id=101+j,priority=1 if eq else 2,status=STATES[old])
                if dirty:
                    v.stale.add(str(j))
                    ok.update((Action(LIST),Action(GET,j)))
                elif next_required(g,old,eq)!=STOP:
                    ok.add(Action(next_required(g,old,eq),j))
            choices = v.candidates()
            pick = choices[action(v.features(choices),self.w)]
            self.assertIn(pick,ok or {Action(STOP)})


if __name__=="__main__":
    unittest.main()
