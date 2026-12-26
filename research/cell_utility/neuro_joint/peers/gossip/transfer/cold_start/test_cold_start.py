from datetime import datetime, timedelta
import json
import os
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, skipUnless

import numpy as np

from ..calendar.snapshots import SEEDS
from ..calendar.study import STREAMS
from ..policy import Inputs, Panel
from ..sequence.events import Event
from .causal import ARMS, History, baselines, broadcast, score, trial
from .study import run
from .wire import N, SCALE, decode, encode, reduce


HERE = Path(__file__).parent


class ColdWire(TestCase):
    def test_ownership_and_bounds(self):
        rng = np.random.default_rng(99)
        for n in range(N+1):
            table = rng.integers(1,90,(n,2,2))
            table.sort(axis=2)
            table = table[:,:,::-1]
            active = np.arange(N)<n
            out = reduce(table,active,42)
            other = reduce(table[::-1],active,42)
            self.assertEqual(out.bill["extra"], 0 if not n else 27*(n-1)+23*(N-n))
            np.testing.assert_array_equal(out.priors,other.priors)
            if n==0:
                np.testing.assert_array_equal(out.priors,.5)
        # One small positive endpoint and one large negative endpoint.
        rows = np.array([[[1,1],[0,0]],[[999,0],[0,0]]])
        out = reduce(rows,np.arange(N)<2,0)
        self.assertLess(out.priors[0,0],.01)
        self.assertGreater(out.priors[1,0],.29)
        self.assertEqual(out.priors[0,1],.5)
        self.assertEqual(out.priors[2,0],out.priors[2,1])

    def test_reject_malformed_and_stale(self):
        fields = b"RP",b"U",4,19,2
        table = np.array([[4,2],[3,2]])
        wire = encode(*fields,table)
        np.testing.assert_array_equal(decode(wire,*fields),table)
        for altered in ((b"RB",b"U",4,19,2),(b"RP",b"U",3,19,2),(b"RP",b"U",4,20,2)):
            with self.assertRaises(ValueError):
                decode(wire,*altered)
        with self.assertRaises(ValueError):
            decode(wire[:-1],*fields)
        for bad in ([-1,0],[0,1],[65536,0]):
            with self.assertRaises(ValueError):
                encode(*fields,np.array([bad,[3,2]]))
        with self.assertRaises(ValueError):
            encode(b"RE",b"U",4,19,2,np.array([SCALE*2+1,0]))
        with self.assertRaises(ValueError):
            encode(b"RP",b"D",4,19,2,np.array([SCALE+1,0]))


class LocalFeedback(TestCase):
    def test_role_history_only(self):
        h = History()
        p = np.full((4,3,2),.5)
        np.testing.assert_array_equal(baselines(p,h)[:,0:4],.5)
        x,y = np.array([0,1,0]),np.array([1,0,1])
        h.settle(0,x,y)
        np.testing.assert_array_equal(baselines(p,h)[0,5],[4/6,2/5])
        with self.assertRaises(ValueError):
            h.settle(0,x,y)

    def test_no_training_and_strict_receipt(self):
        start = datetime(2025,1,1)
        x = Inputs((bytes(64),),np.array([0]),np.array([0]),1)
        def series(observed):
            events,states = [],{}
            for i in range(3):
                t = start+timedelta(minutes=i)
                end = t+timedelta(minutes=1)
                y = np.array([observed if not i else 1])
                events.append(Event(str(i),"airline",t,end,Panel(x,y),y))
                empty = SimpleNamespace(levels=np.zeros(N,dtype=int),
                                        fit=(None,)*N,refit=(None,)*N)
                models = {s:empty for s in SEEDS}
                states[t] = (models,*broadcast(models,i))
            return trial(events,states,1)
        first = series(0)
        second = series(1)
        for r in first+second:
            self.assertTrue((r.strata==0).all())
            np.testing.assert_array_equal(r.metrics[:,ARMS.index("pool_h")],
                                          r.metrics[:,ARMS.index("history")])
        self.assertFalse(first[1].prior_history)
        self.assertTrue(first[2].prior_history)
        np.testing.assert_array_equal(first[1].metrics,second[1].metrics)
        self.assertGreater(first[2].metrics[0,ARMS.index("history"),0],
                           second[2].metrics[0,ARMS.index("history"),0])

    def test_harm_and_accounting(self):
        forecast = np.full((1,STREAMS,len(ARMS)),.5)
        forecast[:,:,ARMS.index("pool_h")] = .75
        metrics,terms = score(forecast,np.array([0]))
        np.testing.assert_array_equal(metrics[:,0,2],1)
        np.testing.assert_array_equal(terms[:,0],.25)
        np.testing.assert_array_equal(terms[:,1],.0625)


class Reproduction(TestCase):
    def test_calendar_comparison(self):
        data = json.loads((HERE/"results.json").read_text())
        reference = json.loads((HERE.parent/"calendar"/"results.json").read_text())
        for cadence,allocations in data["results"].items():
            for mode,case in allocations.items():
                old = reference["results"][cadence][mode]
                self.assertEqual(case["traffic"]["totals"]["ward"],old["traffic"]["calendar"]["combined"])
                for panel,groups in case["scores"].items():
                    for group,baseline in old["scores"][panel].items():
                        scores = groups[group]["scores"]
                        for arm,previous in (("calendar","causal"),("refit_all","refit")):
                            ref = baseline["scores"][previous]
                            np.testing.assert_allclose(scores[arm][:2],
                                        [ref["brier"],ref["hit"]],rtol=0,atol=1e-12)
                    avail = reference["availability"][cadence]["modes"][mode]["overall"][panel]
                    self.assertEqual(groups["overall"]["count"],avail["starts"]*2)
                    self.assertEqual(groups["overall"]["count"]-groups["local"]["count"],
                                     avail["by_level"]["empty"]["starts"]*2)

    @skipUnless(os.environ.get("MINI_TREE"),"pinned public archive required")
    def test_full(self):
        self.assertEqual(run(os.environ["MINI_TREE"]),json.loads((HERE/"results.json").read_text()))
