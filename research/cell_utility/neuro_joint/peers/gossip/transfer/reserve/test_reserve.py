from datetime import datetime, timedelta
import json
import os
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, skipUnless

import numpy as np

from ..sequence.events import schedule
from .policy import ARMS, BOUNDED, BUDGET, Reserve, radius, score, worst_interval
from .study import run


HERE = Path(__file__).parent
PRIORS = np.array([[1.,0.],[.75,.75]])


class Reservations(TestCase):
    def test_worst_cost_and_roles(self):
        x = np.array([0,1])
        policy = Reserve()
        d = policy.issue(PRIORS,np.array([True,False]))
        self.assertAlmostEqual(d[0,0,0],radius(np.asarray(BUDGET/8)))
        self.assertAlmostEqual(d[0,0,0],-d[0,0,1])
        np.testing.assert_array_equal(d[1],0)
        worst = score(d,x,[0,1])
        np.testing.assert_allclose(worst[0,:4,0],policy.book[0][0,:4])
        self.assertEqual(worst[0,6,0],.75)
        np.testing.assert_allclose(worst[0,:,0],
                 ((((.5+d[0])-[0,1])**2)-.25).mean(axis=1))

    def test_noncontiguous_filter_is_unsafe(self):
        # Paced use alternates one exact adverse loss and two small wins.
        # The only chosen rows are adverse, even though every interval is capped.
        q = Reserve()
        gains = []
        for i in range(93):
            d = q.issue(PRIORS,np.array([True]))
            y = [int(i%3!=0)]
            gains.append(score(d,[0],y)[0,0,0])
            q.settle(i,[0],y)
        self.assertLessEqual(worst_interval(np.array(gains)),BUDGET+1e-12)
        self.assertGreater(np.mean(gains[::3]),.001)
        self.assertGreater(sum(gains[::3]),BUDGET)

    def test_missing_and_delayed_settlements(self):
        rng = np.random.default_rng(8)
        for schedule_kind in ("late","none","wrong"):
            policy = Reserve()
            realized, observations = [],[]
            for i in range(100):
                if schedule_kind=="late":
                    for k in tuple(policy.pending):
                        if rng.random()<.05:
                            policy.settle(k,*observations[k])
                d = policy.issue(PRIORS,np.array([True]))
                x = np.array([0,1])
                y = np.array([0,1]) if schedule_kind=="wrong" else rng.integers(2,size=2)
                realized.append(score(d,x,y)[...,0])
                observations.append((x,y))
            actual = np.stack(realized)
            peak = policy.audit(actual)
            self.assertTrue((peak[:,BOUNDED]<=BUDGET+1e-12).all())
            for i in range(len(actual)):
                check = np.cumsum(actual[i:,0,:],axis=0)
                self.assertTrue((check[:,BOUNDED]<=BUDGET+1e-12).all())
            if schedule_kind=="wrong":
                self.assertGreater(peak[0,ARMS.index("pool")],1.)
                self.assertGreater(peak[0,ARMS.index("per_start")],BUDGET)

    def test_reject_invalid_updates(self):
        q = Reserve()
        q.issue(PRIORS,np.array([True]))
        for i,x,y in ((1,[0],[0]),(0,[2],[0]),(0,[0],[2]),(0,[],[])):
            with self.assertRaises(ValueError):
                q.settle(i,x,y)
        self.assertIn(0,q.pending)
        q.settle(0,[0],[0])
        with self.assertRaises(ValueError):
            q.settle(0,[0],[0])
        with self.assertRaises(ValueError):
            q.issue(PRIORS,np.array([True,False]))

    def test_equal_end_is_unavailable(self):
        t = datetime(2026,1,1)
        events = [SimpleNamespace(domain="airline",start=t+timedelta(minutes=i),
                                  end=t+timedelta(minutes=i+1)) for i in range(4)]
        self.assertEqual(schedule(events,"recorded").release,((),(),(0,),(1,)))
        self.assertEqual(schedule(events,"delay60").release,((),(),(),(0,)))


class Exposure(TestCase):
    def test_unbounded_controls_recover_original(self):
        raw = json.loads((HERE/"results.json").read_text())
        reference = json.loads((HERE.parent/"cold_start"/"results.json").read_text())
        for key,cadence in (("minute","1"),("five","5")):
            for mode,result in raw["results"][key]["modes"].items():
                prior = reference["results"][cadence][mode]["scores"]["all"]
                for g in ("overall","airline","retail","telecom"):
                    for k in ("pool","blind"):
                        changes = result["scores"][g]["changes"][k]
                        difference = np.array(prior[g]["scores"][k])-prior[g]["scores"]["calendar"]
                        np.testing.assert_allclose(changes[:3],difference[[0,1,3]],atol=1e-12,rtol=0)

    @skipUnless(os.environ.get("MINI_TREE"),"pinned public archive required")
    def test_rebuild(self):
        self.assertEqual(run(os.environ["MINI_TREE"]),json.loads((HERE/"results.json").read_text()))
