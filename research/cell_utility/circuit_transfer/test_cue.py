from pathlib import Path
from decimal import Decimal, localcontext
import json
import unittest

import numpy as np

import cue as c
import cue_run as r


def stream(own,peers):
    first = group = verify = c.H+1
    local = [0]
    others = [0]
    start = None
    for j,(x,y) in enumerate(zip(own,peers),1):
        local.append(local[-1]+int(x))
        others.append(others[-1]+int(y))
        if start is None:
            best = min(range(j),key=lambda k:others[k])
            if others[-1]-others[best]>=c.TARGET:
                first = j
                start = best
        if any(local[j]+others[j]-local[k]-others[k]>=c.TARGET for k in range(j)):
            group = min(group,j)
        if (any(local[j]-local[k]>=c.HALF for k in range(j)) or
            (start is not None and local[j]-local[start]>=c.CONFIRM)):
            verify = min(verify,j)
    return first,group,verify


class Peer(unittest.TestCase):
    def test_local(self):
        groups,graphs = c.topology(0)
        for scenario in ("clean","group","mixed","late"):
            n,x,_,_ = c.deployment(0,groups,scenario)
            own = c.increments(n[:1],x[:1])
            other = c.peer_sum(own,graphs["weak"])
            s,_ = c.onset(other)
            p,v = c.monitor(own,other)
            for k in range(c.CELLS):
                self.assertEqual(stream(own[0,k],other[0,k]),(s[0,k],p[0,k],v[0,k]))

    def test_auxiliary(self):
        own = np.zeros((1,16,c.H),dtype=np.int64)
        other = own.copy()
        other[0,0,3] = c.TARGET
        when,j = c.onset(other)
        self.assertEqual((when[0,0],j[0,0]),(4,0))
        own[0,0,0] = c.CONFIRM
        self.assertEqual(c.monitor(own,other)[1][0,0],4)
        other[0,0,5:] = c.TARGET*2
        self.assertEqual(c.monitor(own,other)[1][0,0],4)
        with self.assertRaises(ValueError):
            c.peer_sum(own,[[i] for i in range(16)])
        with self.assertRaises(ValueError):
            c.affinity(own[0].T[:48],own[0].T[:48])

    def test_margins(self):
        with localcontext() as ctx:
            ctx.prec = 70
            for t,w in ((40,c.CONFIRM),(2560,c.TARGET),(5120,c.HALF)):
                self.assertLessEqual(Decimal(t).ln()*(1<<40),w)
                self.assertGreater(Decimal(t).ln()*(1<<40),w-1)

    def test_folds(self):
        q = json.loads(Path(__file__).with_name("cue_result.json").read_bytes())
        for i,fold in enumerate(q["folds"]):
            groups,views = c.topology(i)
            self.assertEqual(groups.tolist(),fold["groups"])
            for key,g in fold["learned"].items():
                self.assertEqual(views[key],g)
            if i==0:
                self.assertEqual(r.fold(i),fold)
        self.assertEqual(r.describe(q["folds"]),{k:q[k] for k in ("summary","gate")})
        self.assertTrue(q["gate"]["strong-check"]["passed"])
        self.assertFalse(q["gate"]["weak-check"]["passed"])
