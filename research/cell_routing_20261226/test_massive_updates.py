"""Replay supports, one-use authority, stale results, failed delivery and exact restoration."""
from dataclasses import replace
from pathlib import Path
import json
import unittest
import numpy as np

from massive_data import ROOT
from massive_online import fixed,streams
from massive_prior import external
from massive_step import evaluate,models,records
from massive_updates import Local


class Update(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.task,bank,cls.frozen = fixed(ROOT,True)
        cls.log = records(cls.task,bank)
        cls.prior = external(cls.task)

    def reset(self):
        return Local(self.frozen.x,self.task.owner,2*self.prior.p,64)

    def test_consent(self):
        s = self.reset()
        values = dict(route_ok=True,complete=True)
        i = int(self.task.owner[0])
        with self.assertRaises(ValueError):
            s.grant(1,learn=False,steps=True)
        with self.assertRaises(ValueError):
            s.begin(1,0)
        s.grant(1,learn=True,steps=True)
        ticket = s.begin(1,0)
        with self.assertRaises(ValueError):
            s.deliver(replace(ticket),i,0,**values)
        s.revoke(1)
        s.grant(1,learn=True,steps=True)
        with self.assertRaises(ValueError):
            s.deliver(ticket,i,0,**values)
        t = s.begin(1,1)
        s.cancel(t)
        with self.assertRaises(ValueError):
            s.deliver(t,i,0,**values)
        self.assertEqual(len(s.delivered),0)
        self.assertFalse(s.leaf.bits.any())

    def test_conflicting_delivery(self):
        s = self.reset()
        i = int(self.task.owner[0])
        s.grant(1,learn=True,steps=False)
        for d,a,r,g in [(i,0,False,True),(i,150,True,True),(i+1,0,True,True),(i,0,1,False)]:
            t = s.begin(1,0)
            with self.assertRaises(ValueError):
                s.deliver(t,d,a,route_ok=r,complete=g)
            self.assertNotIn(t,s.pending)
        self.assertEqual(s.deliver(s.begin(1,0),i,0,route_ok=True,complete=False),("reject",0,0))
        self.assertFalse(s.route.bits.any())
        self.assertEqual(s.deliver(s.begin(1,0),i,0,route_ok=True,complete=True),("duplicate",0,0))
        self.assertFalse(s.leaf.bits.any())

    def test_last_witness(self):
        s = self.reset()
        i = int(self.task.owner[0])
        for k in [1,2,4]:
            s.grant(k,learn=True,steps=True)
        def accept(k,a=0):
            return s.deliver(s.begin(k,0),int(self.task.owner[a]),a,route_ok=True,complete=True)
        self.assertEqual(accept(1),("complete",1,1))
        self.assertEqual(accept(2),("complete",0,0))
        before = [r.fit.w.copy() for r in [s.route,s.leaf]]
        with self.assertRaises(ValueError):
            accept(4,1)
        s.revoke(1)
        for w,r in zip(before,[s.route,s.leaf],strict=True):
            self.assertTrue(np.array_equal(w,r.fit.w))
            self.assertEqual(r.bits[0],2)
        s.revoke(2)
        self.assertLess(max(s.verify()),1e-9)
        self.assertLess(np.max(abs(s.leaf.fit.w-2*self.prior.p)),1e-9)

    def test_two_permissions(self):
        for use_steps in (True,False):
            s = self.reset()
            s.grant(2,learn=True,steps=use_steps)
            for batch in streams(self.task):
                for i in batch:
                    y = int(self.log.proposed[i,1])
                    s.deliver(s.begin(2,i),int(self.task.owner[y]),y,
                              route_ok=bool(self.log.prefixes[i]&2),complete=bool(self.log.actions[i]&2))
            s.verify()
            self.assertEqual(np.count_nonzero(s.route.bits),150 if use_steps else 71)
            self.assertEqual(np.count_nonzero(s.leaf.bits),71)
            leaf,whole,prefix = models(self.task,self.log,self.prior.x,2,(self.prior.p,"shift",64,2))
            self.assertLess(np.max(abs(s.leaf.fit.w-leaf)),1e-9)
            self.assertLess(np.max(abs(s.route.fit.w-(prefix if use_steps else whole))),1e-9)

    def test_steps(self):
        report,witness = evaluate()
        for k,name in enumerate(["massive_step.json","massive_step_pairs.json"]):
            self.assertEqual(json.loads(Path(__file__).with_name(name).read_bytes()),
                             json.loads(json.dumps((report,witness)[k])))
        for method,rows in witness.items():
            stats = report["second"][method+"7"]["results"]["complete"]["paired"]
            a = sum((r[1]>>4).bit_count() for r in rows)
            b = sum((r[2]>>4).bit_count() for r in rows)
            self.assertEqual([a,b],[stats["wins"],stats["losses"]])
            self.assertTrue(all(not r[1]&r[2] for r in rows))


if __name__=="__main__":
    unittest.main()
