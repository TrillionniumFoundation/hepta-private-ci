from copy import deepcopy
import os
import unittest
from unittest.mock import patch

import numpy as np

from ticket_env import (Action, Goal, Scenario, Session, View, accepted, runtime,
                        USER, CREATE, LIST, EDIT, CLOSE, RESOLVE, STOP, play, scenario)
from ticket_fit import (action, forward, grad, init, padded, ridge, subsets, table)


def small():
    g = Goal("a","b",4,"Closed","fixed")
    start = dict(ticket_counter=9,current_user=USER,ticket_queue=[
        dict(id=8,title="a",description="b",status="Open",priority=1,created_by=USER)])
    return Scenario((g,),start,0,())


class Algebra(unittest.TestCase):
    def test_sums(self):
        gen = np.random.default_rng(54)
        rows = [(gen.integers(0,2,(i+2,64),dtype=np.uint8),1) for i in range(4)]
        for p in (True,False):
            groups = [table([r],p) for r in rows]
            self.assertTrue(np.array_equal(sum(groups),table(rows,p)))
            masks = subsets(groups)
            for code,m in masks.items():
                y = [row for j,row in enumerate(rows) if code>>j&1]
                self.assertTrue(np.array_equal(m,ridge(table(y,p))))

    def test_pair_permutation(self):
        gen = np.random.default_rng(15)
        x = gen.integers(0,2,(10,64),dtype=np.uint8)
        self.assertTrue(np.array_equal(table([(x,1)]),table([(x[::-1],8)])))
        self.assertEqual(action(x,ridge(table([]))),0)

    def test_gradient(self):
        rng = np.random.default_rng(54)
        rows = [(rng.normal(size=(n,64)),0) for n in (2,5)]
        x,y,k = padded(rows)
        p = init(543)
        z = x.reshape(-1,64)
        g = grad(z,y,k,p)
        def loss():
            score = np.where(k,forward(z,p)[0].reshape(k.shape),-np.inf)
            return np.mean(np.log(np.exp(score).sum(1))-score[:,0])
        for w,dw in zip(p,g,strict=True):
            ix = np.unravel_index(abs(dw).argmax(),w.shape)
            old = w[ix]
            w[ix] = old+1e-6
            a = loss()
            w[ix] = old-1e-6
            b = loss()
            w[ix] = old
            self.assertAlmostEqual((a-b)/2e-6,dw[ix],places=6)

    def test_identity(self):
        c = small()
        matched = deepcopy(c.start["ticket_queue"])
        matched[0].update(priority=4,status="Closed",resolution="fixed")
        self.assertTrue(accepted(c,matched,9))
        self.assertFalse(accepted(c,matched*2,9))
        self.assertFalse(accepted(c,matched,10))
        matched[0]["id"] = 9
        self.assertFalse(accepted(c,matched,9))

    def test_observation(self):
        c = small()
        v = View(c.requests)
        x = v.features(v.candidates())
        self.assertEqual(x.shape,(3,64))
        self.assertEqual([a.op for a in v.candidates()],[STOP,LIST,CREATE])
        for i in range(256):
            case = scenario("train",i)
            present = {row["title"] for row in case.start["ticket_queue"]}
            self.assertTrue(all(g.title in present or g.state=="Open" for g in case.requests))


@unittest.skipUnless(os.getenv("TICKET_API"),"pinned local simulator")
class Sandbox(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.api = runtime(os.environ["TICKET_API"])

    def test_copy_and_reload(self):
        case = small()
        s = Session(self.api,case)
        s.apply(Action(LIST))
        s.apply(Action(EDIT,0))
        self.assertEqual(s.api.ticket_queue[0]["priority"],4)
        self.assertEqual(s.view.known["a"]["priority"],1)
        self.assertEqual(s.view.stale,{"a"})
        s.apply(Action(LIST))
        self.assertEqual(s.view.known["a"]["priority"],4)
        self.assertEqual(case.start["ticket_queue"][0]["priority"],1)

    def test_policy_violation(self):
        s = Session(self.api,small())
        for c in [Action(LIST),Action(EDIT,0),Action(CLOSE,0),Action(RESOLVE,0),
                  Action(CLOSE,0),Action(STOP)]:
            s.apply(c)
        m = s.evaluate()
        self.assertEqual([m["match"],m["success"],m["bad_close"]],[1,0,1])

    def test_no_teacher(self):
        with patch("ticket_env.expert",side_effect=RuntimeError("unexpected")):
            result,trace,_ = play(self.api,small(),lambda x:0)
            self.assertEqual(result["success"],0)
            self.assertEqual(trace,[(0,-1)])

    def test_termination(self):
        result,_,_ = play(self.api,small(),lambda x:1)
        self.assertEqual((result["success"],result["steps"],result["stopped"]),(0,11,0))

    def test_fault(self):
        c = small()
        retry = Scenario(c.requests,c.start,c.style,(1,3))
        result,_,_ = play(self.api,retry)
        self.assertEqual([result["success"],result["transient"],result["writes"]],[1,2,3])


if __name__=="__main__":
    unittest.main()
