from unittest import TestCase

import numpy as np

from ..direct_plane.replay import replay as baseline
from ..direct_process.test_process import sample
from ..direct_residual.replay import panel
from .freeze import ARMS,PRIMARY,rebuild
from .score import contrast,estimate
from .targets import align,project


class Transfer(TestCase):
    def test_binding(self):
        blocks = sample()
        prior,_ = panel(blocks)
        control,_ = baseline(blocks,"plain")
        models,fees = rebuild(blocks,prior,control)
        self.assertEqual(set(models),set(fees))
        self.assertEqual(set(models),set(ARMS))
        self.assertTrue(fees["plain"]["fee"]<fees[PRIMARY]["fee"])
        prior[PRIMARY]["waves"][-1]["model"] = "wrong"
        with self.assertRaises(ValueError):
            rebuild(blocks,prior,control)

    def test_visibility(self):
        def source(words,actions):
            messages = [dict(role="user",tool_calls=[dict(name=words)]),
                        dict(role="tool",requestor="user",content=words),
                        dict(role="user",content="visible"),
                        dict(role="assistant",tool_calls=actions),
                        dict(role="assistant",content=words)]
            return [dict(task_id="dummy",trial=i,messages=messages,prompt=words) for i in range(4)]
        a,info = project(source("hidden",[]))
        b,_ = project(source("other",[dict(name="example")]))
        self.assertEqual(info["hidden_user"],4)
        self.assertEqual(info["hidden_tool"],4)
        first = next(iter(a.values()))[0][1][0]
        second = next(iter(b.values()))[0][1][0]
        self.assertTrue(np.array_equal(first[0],second[0]))
        self.assertNotEqual(first[1],second[1])
        hash_ = next(iter(a.values()))[0][2]
        model = {"test":{k:np.zeros(321) for k in ARMS}}
        study = estimate(a,model,{"test":{hash_}})
        self.assertEqual(study["paths"]["test"]["overlap"]["ignored_episodes"],4)
        self.assertEqual(study["constant"],dict(brier=.25,hit=1.))
        self.assertIsNone(study["paths"]["test"]["metrics"]["plain"]["filtered"])

    def test_matching(self):
        a = {"a":[(t,[(0,0)]*10,None) for t in range(4)]}
        b = {"a":[(t,[(1,1)]*9,None) for t in range(4)]}
        sets,detail = align(a,b)
        self.assertEqual([detail[k] for k in ("matched","used","capped")],[36,32,1])
        self.assertEqual(detail["calls"],dict(pair=16,complement=16))
        self.assertTrue(all(x[0]+y[0]==1 for x,y in zip(*sets.values(),strict=True)))
        b["a"][0] = 8,[],None
        with self.assertRaises(ValueError):
            align(a,b)

    def test_resampling(self):
        sample = {k:np.zeros(2) for k in ARMS}
        sample[PRIMARY] = np.array([1.,-1.])
        result = contrast([sample]*12)
        for v in result.values():
            self.assertEqual(v["path_wins"]+v["path_losses"],0)
            self.assertEqual(v["task_wins"],1)
            self.assertEqual(v["interval"],[-1.,1.])
