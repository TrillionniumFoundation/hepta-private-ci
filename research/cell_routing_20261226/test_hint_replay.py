"""Differential and negative controls on non-corpus arrays."""
import copy
from unittest import TestCase

import numpy as np

from hint_replay import assess,domain,gate
from hint_trial import run


class Replay(TestCase):
    def sample(self):
        g=np.random.default_rng(24221)
        q=dict(x=g.normal(size=(36,14)),y=np.arange(36)%7,p=g.normal(size=(7,14)),
               group=np.arange(36),test=np.arange(85)%8-1,z=g.normal(size=(85,14)),
               keep=np.arange(85)%5!=1)
        q["x"][-1]=q["x"][0]
        q["group"][-1]=0
        return q,run(q),run(q,clock=True)

    def test_all_methods_and_tampering(self):
        q,r,t=self.sample()
        v=domain(q,r,t)
        self.assertEqual(v["quality"],r["quality"])
        for name in ("all","unique"):
            missed=r["panels"][name]["missed"]
            self.assertTrue(all(sum(x.values())==missed for x in v["rejections"][name].values()))
        for path in (("actions","cov_only"),("panels","all","false_calls"),
                     ("panels","unique","gain","lost"),("detector","accepted")):
            bad=copy.deepcopy(r)
            row=bad
            for k in path[:-1]:
                row=row[k]
            row[path[-1]]=None
            with self.assertRaises(ValueError):
                domain(q,bad,t)
        for key in ("bp","adaptive"):
            bad=copy.deepcopy(t)
            bad["medians"][key][0]+=1
            with self.assertRaises(ValueError):
                domain(q,r,bad)

    def test_exact_accounting(self):
        labels=np.array([0,1,2,3,-1,-1])
        a=np.array([0,0,2,2,0,2])
        b=np.array([1,1,2,3,0,0])
        served=np.array([True,True,False,False,True,False])
        row,parts=assess(labels,np.ones(6,bool),served,
                         dict(adaptive=a,bp=b,fixed=a,pooled=b,prior=b),4)
        self.assertEqual(parts["adaptive"],dict(useful_rejected=1,errors_prevented=1))
        self.assertEqual(parts["bp"],dict(useful_rejected=2,errors_prevented=0))
        self.assertEqual(row["false_calls"],1)
        self.assertEqual(row["arms"]["adaptive"]["wrong"],1)
        self.assertEqual(row["arms"]["adaptive"]["balanced"],"3/8")
        self.assertEqual(row["gain"]["delta"],[1,-1,0,0])

    def test_same_text_out(self):
        raw=np.eye(8)
        with self.assertRaises(ValueError):
            gate(raw,np.arange(8),np.zeros(8),raw)
        called,cfg=gate(raw,np.arange(8),np.arange(8),raw)
        self.assertEqual(cfg,dict(accepted=8,train=8,threshold=0.,rejected=0))
        self.assertTrue(called.all())
