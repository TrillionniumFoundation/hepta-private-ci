from dataclasses import replace
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
from unittest import TestCase, skipUnless

import numpy as np

from ..policy import Panel
from ..statistics.test_statistics import trial
from .evaluate import ARMS, execute, regret
from .events import Event, schedule, visible_actions
from .fixture import DEPLOYMENTS, Fixture
from .online import Gate, choose, replay
from .study import run


def synthetic():
    rows, values = [], []
    start = datetime(2020,1,1)
    for i,(s,t) in enumerate(((0,5),(1,3),(3,7),(4,8),(6,10),(9,11),(12,13),(15,22))):
        panel = trial(2,0)
        observed = np.ones(2, dtype=int)
        rows.append(Event(str(i),"airline",start+timedelta(seconds=s),start+timedelta(seconds=t),
                          Panel(panel.inputs,observed.copy()),observed))
        values.append((np.full((2,DEPLOYMENTS),.2),np.full((2,DEPLOYMENTS,2),.6)))
    return Fixture(tuple(rows),tuple(values))


def choices(f,clock="recorded"):
    return replay(schedule(f.events,clock),DEPLOYMENTS,f.disclose)[0]


class SequenceTests(TestCase):
    def test_visible_reconstruction(self):
        episode = dict(messages=[
            dict(role="assistant"),dict(role="user"),
            dict(role="user",tool_calls=[{}]), dict(role="tool",requestor="user"),
            dict(role="assistant",tool_calls=[{}]), dict(role="tool",requestor="assistant"),
            dict(role="assistant",tool_calls=[])])
        np.testing.assert_array_equal(visible_actions(episode),[1,0])

    def test_overlaps_and_feedback_delays(self):
        f = synthetic()
        plan = schedule(f.events,"recorded")
        self.assertEqual(plan.release[:5],((),(),(),(1,),(0,)))
        self.assertEqual(plan.release[5],(2,3))
        self.assertEqual(plan.release[6],(4,5))
        self.assertEqual(plan.info["before_final_start"],7)
        self.assertEqual(schedule(f.events,"sparse").info["before_final_start"],1)
        self.assertEqual(schedule(f.events,"delay60").info["before_final_start"],0)
        np.testing.assert_array_equal(choices(f,"delay60"),.5)
        np.testing.assert_array_equal(choices(f,"none"),.5)
        with self.assertRaises(ValueError):
            replay(replace(plan,release=((0,),*plan.release[1:])),DEPLOYMENTS,f.disclose)

    def test_visibility_clock_distinguishes_scorer_from_feedback(self):
        f = synthetic()
        e = f.events[0]
        actor = replace(e,observed=1-e.observed)
        scorer = replace(e,panel=Panel(e.panel.inputs,1-e.panel.y))
        old = choices(f)
        feedback = choices(replace(f,events=(actor,*f.events[1:])))
        hidden = choices(replace(f,events=(scorer,*f.events[1:])))
        np.testing.assert_array_equal(old,hidden)
        np.testing.assert_array_equal(old[:4],feedback[:4])
        self.assertFalse(np.array_equal(old[4],feedback[4]))
        immediate = choices(replace(f,events=(actor,*f.events[1:])),"immediate")
        np.testing.assert_array_equal(immediate[0],.5)
        self.assertFalse(np.array_equal(immediate[1],old[1]))

    def test_duplicate_receipts(self):
        gate = Gate((2,2))
        a = np.ones((2,2))
        with self.assertRaises(ValueError):
            gate.settle(0,a,a)
        gate.begin()
        gate.settle(0,a,a)
        with self.assertRaises(ValueError):
            gate.settle(0,a,a)
        with self.assertRaises(ValueError):
            gate.settle(1,a,a)
        gate.begin()
        with self.assertRaises(ValueError):
            gate.settle(1,a,2*a)

    def test_static_bound_and_best_fixed(self):
        rng = np.random.default_rng(417)
        p,q,y = rng.random((3,200,15))
        a,b = (q-p)**2,(q-p)*(y-p)
        predictor = choose(a.cumsum(axis=0)-a,b.cumsum(axis=0)-b)
        best,cost,limit,penalty = regret(a,b,predictor)
        self.assertLess(np.max(penalty),1e-10)
        self.assertTrue((cost <= limit+1e-9).all())
        regret(a,b,np.full_like(p,.5))
        loss = lambda w: ((p+w*(q-p)-y)**2).sum(axis=0)
        np.testing.assert_allclose(loss(predictor)-loss(best),cost,atol=1e-12)
        for t in np.linspace(0,1,21):
            self.assertTrue((loss(t) >= loss(best)-1e-12).all())
        data = execute(synthetic(),"none")
        row = data["groups"]["overall"]["scores"]
        np.testing.assert_array_equal(row[:,0],row[:,ARMS.index("half")])

    def test_archived_clocks(self):
        x = json.loads(Path(__file__).with_name("results.json").read_text())
        self.assertEqual(x["price"]["total"],14523)
        self.assertEqual(sum(v["actions"] for v in x["visibility"]["counts"].values()),6506)
        for mode in x["regimes"].values():
            for name,row in mode["clocks"].items():
                self.assertGreaterEqual(row["regret"]["minimum_slack"],-1e-10)
                if name=="none":
                    metrics = row["groups"]["overall"]["metrics"]
                    self.assertEqual(metrics["half"],metrics["adaptive"])
                for receipt in row["clock"]:
                    count = sum(receipt[k] for k in ("before_final_start","never_available","remaining"))
                    self.assertEqual(count,receipt["starts"])

    @skipUnless(os.environ.get("MINI_TREE"), "pinned public archive required")
    def test_complete_rebuild(self):
        self.assertEqual(run(os.environ["MINI_TREE"]),
                         json.loads(Path(__file__).with_name("results.json").read_text()))
