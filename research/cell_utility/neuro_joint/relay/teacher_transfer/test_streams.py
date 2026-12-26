from collections import Counter
from unittest import TestCase

import numpy as np

from .scoring import record
from .streams import matched,target_rows,visible


class Checks(TestCase):
    def test_visible(self):
        q = dict(role="user",content="order address")
        a = dict(role="assistant",content="private",tool_calls=[dict(name="check")])
        b = dict(role="assistant",content="response")
        h = dict(role="user",content="address",tool_calls=[dict(name="find")])
        t = dict(role="tool",requestor="user")
        audit = Counter()
        left,_ = visible({"messages":[q,h,t,a,q,b]},audit)
        right,_ = visible({"messages":[q,b,dict(role="user",content="other"),a]},Counter())
        self.assertEqual([y for _,y in left],[1,0])
        self.assertEqual([y for _,y in right],[0,1])
        self.assertTrue(np.array_equal(left[0][0],right[0][0]))
        self.assertEqual(audit["hidden_user"],1)
        self.assertEqual(audit["hidden_tool"],1)
        changed,_ = visible({"messages":[q,b,q,b]},Counter())
        self.assertFalse(np.array_equal(left[1][0],changed[1][0]))

    def test_match(self):
        def data(i):
            events = lambda n:[(np.array([i,n]),i%2)]
            return {"a":[(2,events(1)+events(3),"e"),(1,events(0)+events(2)+events(4),"d")],
                    "b":[(0,events(0),"f")]}
        tables,meta = matched(data(0),data(1))
        self.assertEqual(meta["omitted"],1)
        self.assertEqual(meta["rows"],4)
        for key,y in zip(("first","second","pair","complement"),
                         ([0]*4,[1]*4,[0,1,0,1],[1,0,1,0]),strict=True):
            self.assertEqual(tables[key][0][:,1].tolist(),list(range(4)))
            self.assertEqual(tables[key][0][:,0].tolist(),y)
            self.assertEqual(tables[key][1].tolist(),y)
        _,_,_,clean,meta = target_rows(data(0),{"e","f"})
        self.assertEqual((meta["ignored_tasks"],meta["ignored_rows"],int(clean.sum())),(1,3,3))

    def test_task_weight(self):
        scores = np.array([[0.,1.,.5],[1.,1.,.5]])
        y = np.array([0.,1.,1.])
        loss,stats = record(scores,y,np.array([1,1,2]))
        self.assertEqual(loss.tolist(),[.25,.25])
        self.assertAlmostEqual(stats["hit"],.375)
        self.assertAlmostEqual(stats["predicted_calls"],.375)
