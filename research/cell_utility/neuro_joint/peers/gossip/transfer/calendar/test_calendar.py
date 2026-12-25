from dataclasses import replace
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import patch

import numpy as np

from ..directions.local import candidates as original_candidates
from ..directions.reduce import own
from ..directions.wire import replay
from ..sequence.events import Event
from ..sequence.online import Gate
from ..statistics.test_statistics import fake, trial
from .snapshots import (Entry, LEVELS, MODES, SEEDS, cut, eligible, predict,
                        release, train)
from .study import STREAMS, run, run_trial
from .tree import N, candidates, decode, encode, reduce, roster, subtree_sizes


class MembershipTests(TestCase):
    def test_all_active_sizes_and_original_equivalence(self):
        p,c = fake()
        for n in range(1,N+1):
            table,ids,cost = reduce(p[:n],c[:n],n)
            self.assertEqual(cost["frames"],2*(n-1))
            self.assertEqual(len(table.counts),min(n,16))
            np.testing.assert_array_equal(table.counts,np.bincount(ids))
            if n>1:
                m,q = candidates((p[0],),ids[0],table)
                self.assertEqual(m.sum(),n-1)
                self.assertTrue(np.all((0<=q)&(q<=1)))
        old,labels,budget = replay(p,c,"ward",0)
        np.testing.assert_array_equal(old.values,table.values)
        np.testing.assert_array_equal(labels,ids)
        self.assertEqual(cost["total"],budget["total"])
        for i in range(N):
            m,q = candidates((p[i],),ids[i],table)
            a,b = original_candidates((p[i],),labels[i],old)
            np.testing.assert_array_equal(m,a)
            np.testing.assert_array_equal(q,b)
        self.assertEqual(roster(np.ones(N,dtype=bool),2),1200)

    def test_stale_membership_and_generation(self):
        p,c = fake()
        sizes = subtree_sizes(5)
        msg = encode(own(p[4],c[4],"ward"),7,4,sizes,False)
        for step, n in ((8,5),(7,6)):
            with self.assertRaises(ValueError):
                decode(msg,step,4,subtree_sizes(n),False)
        with self.assertRaises(ValueError):
            decode(msg[:-1],7,4,sizes,False)


class CalendarTests(TestCase):
    def test_later_and_equal_end_times_cannot_change_training(self):
        stamp = datetime(2025,6,6,12,3,12)
        check_time = cut(stamp,1)
        self.assertEqual(check_time,stamp.replace(second=0))
        self.assertEqual(cut(stamp,5),stamp.replace(minute=0,second=0))
        positive = {"messages":[{"role":"user"},{"role":"assistant","tool_calls":[{"name":"lookup"}]}]}
        negative = {"messages":[{"role":"user"},{"role":"assistant"}]}
        raw,orders = {},{}
        for i in range(N):
            for phase in range(2):
                keys = []
                if i<2:
                    for j in range(6):
                        key = 0,phase,10*i+j,0
                        lag = 1 if j<4 else 4-j
                        raw[key] = Entry(check_time-timedelta(seconds=lag),positive if i else negative)
                        keys.append(key)
                orders[MODES[0],SEEDS[0],i,phase] = tuple(keys)
        inclusive = eligible(raw,check_time)
        self.assertEqual(len(inclusive),16)
        flipped = {key:record if key in inclusive else replace(record,source={"messages":[{}]})
                   for key,record in raw.items()}  # Future malformed payload would fail if projected.
        first,second = [train(release(x,check_time,{}),orders,MODES[0],SEEDS[0],0) for x in (raw,flipped)]
        self.assertEqual(int((first.levels==LEVELS.index("ready")).sum()),2)
        x,y = [predict(snap,trial(3,0).inputs) for snap in (first,second)]
        for a,b in zip(x,y,strict=True):
            np.testing.assert_array_equal(a,b)
        np.testing.assert_array_equal(x[0][:,:,2:],.5)
        np.testing.assert_array_equal(x[1][:,:,2:],0.)
        cache = {}
        release(raw,stamp,cache)
        with self.assertRaises(ValueError):
            release(raw,check_time,cache)

    def test_in_flight_credit_uses_past_forecast(self):
        start = datetime(2025,6,6,12,0,0)
        p = trial(1,0)
        events = [Event(str(j),"airline",start+timedelta(minutes=j),
                        start+timedelta(minutes=j,seconds=30),p,np.ones(1)) for j in (0,1)]
        levels = np.full(N,LEVELS.index("ready"))
        epochs = {e.start:{s:SimpleNamespace(levels=levels) for s in SEEDS} for e in events}
        def fake_forecast(active, inputs):
            b = np.full((1,STREAMS),.1 if active is epochs[start] else .9)
            d = 1-2*b
            return b,d,d
        with patch(__package__+".study.snapshot_forecast",fake_forecast):
            _,_,_,w,receipt = run_trial(events,epochs,1)
        np.testing.assert_array_equal(w[0],.5)
        np.testing.assert_allclose(w[1],(.125+.8*.9)/(.25+.8*.8))
        self.assertEqual(receipt["settled"],1)

    def test_stale_and_duplicate_credit_rejected(self):
        gate = Gate((1,1))
        a,b = np.ones((1,1)), np.zeros((1,1))
        gate.begin()
        gate.settle(0,a,b)
        with self.assertRaises(ValueError):
            gate.settle(0,a,b)
        with self.assertRaises(ValueError):
            gate.settle(1,a,b)

    def test_coverage_and_cold_ties(self):
        data = json.loads(Path(__file__).with_name("results.json").read_text())
        for view in data["availability"].values():
            self.assertEqual(view["released"]+view["unreleased"],740)
            self.assertEqual(view["archive"]["overall"]["total"]["trials"],372)
            for mode in view["modes"].values():
                for cohort in ("all","home"):
                    coverage = mode["overall"][cohort]
                    self.assertEqual(sum(coverage["by_level"][k]["starts"] for k in LEVELS), coverage["starts"])
        for scenarios in data["results"].values():
            for mode in scenarios.values():
                for cell in mode["scores"].values():
                    cold = cell["overall"]["cohorts"]["empty"]["metrics"]
                    self.assertTrue(all(m==dict(brier=.25,hit=0.) for m in cold.values()))

    @skipUnless(os.environ.get("MINI_TREE"), "pinned public archive required")
    def test_full_rebuild(self):
        self.assertEqual(run(os.environ["MINI_TREE"]),
                         json.loads(Path(__file__).with_name("results.json").read_text()))
