import itertools
from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

import numpy as np

from alias_states import ceilings,fit,identities,length,lookups,oracle,verify_tree,visible,ORDER
from alias_trial import HERE,PLAN,PREVIOUS
from tele_data import project


class TestAlias(unittest.TestCase):
    @staticmethod
    def episode():
        return dict(task_id="example",reward_info=dict(reward=0),trial=0,messages=[
            dict(role="user",content="help me with my roaming"),
            dict(role="assistant",tool_calls=[dict(name="enable_roaming",arguments=dict(v=2))]),
            dict(role="user",tool_calls=[dict(name="user_operation")]),
            dict(role="tool",requestor="user",content="hidden"),
            dict(role="tool",requestor="assistant",content="ok"),
            dict(role="assistant",content="done")])

    @staticmethod
    def keys(ep,teacher="mini"):
        return identities(list(project(ep,teacher)),{i:(s,h) for i,s,h in visible(ep,teacher)})

    def test_causal(self):
        ep=self.episode()
        original=self.keys(ep)
        ep["messages"][-1].update(content="changed",tool_calls=[dict(name="suspend_line")])
        ep["messages"][1]["tool_calls"][0]["arguments"]={"n":9}
        ep["messages"][2]["tool_calls"][0]["name"]="other"
        ep["messages"][3]["content"]="private"
        ep.update(trial=1,task_id="another",reward_info=dict(reward=1))
        self.assertEqual(original,self.keys(ep,"claude"))
        ep["messages"][1]["tool_calls"][0]["name"]="disable_roaming"
        changed=self.keys(ep)
        for k in ORDER:
            self.assertEqual(original[k][0],changed[k][0])
        self.assertNotEqual(original["transcript"][1],changed["transcript"][1])

    def test_visible_earlier_reply(self):
        ep=self.episode()
        self.assertEqual([s for i,s,h in visible(ep,"mini")],[(0,-1,-1,3,5),(1,-1,2,3,2)])
        orig=self.keys(ep)
        ep["messages"][4]["content"]="no"
        alt=self.keys(ep)
        self.assertEqual(orig["short"],alt["short"])
        self.assertNotEqual(orig["transcript"],alt["transcript"])
        self.assertEqual([length(n) for n in (0,1,2,3,4,1024,100000)],[0,1,2,2,3,10,10])

    def test_finite_optima(self):
        keys=[0,0,1,1,1]
        w=[F(1,8)]*4+[F(1,2)]
        for y in itertools.product(range(3),repeat=5):
            u=ceilings(keys,y,w)
            for binary in (False,True):
                def score(choice):
                    return sum(t for s,v,t in zip(keys,y,w)
                               if (bool(v)==bool(choice[s]) if binary else v==choice[s]))
                best=max(map(score,itertools.product(range(3),repeat=2)))
                self.assertEqual(u["binary" if binary else "full"],best)

    def test_ties_and_cascade(self):
        src=dict(shared=[0,0,0],local=[0,0,1],short=[0,1,2],transcript=[0,1,2])
        votes,_=fit(src,[3,0,3])
        self.assertEqual(votes["local"][0],0)
        test=dict(shared=[0,0,0,1],local=[0,0,9,8],short=[0,8,9,10],transcript=[9,8,10,11])
        verify_tree(test)
        pred,cov=lookups(votes,test,np.ones(4,np.int64))
        self.assertEqual([cov[k] for k in ORDER],[3,2,1,0])
        self.assertEqual(pred["short"].tolist(),[3,0,3,1])
        self.assertEqual(pred["transcript_only"].tolist(),[1]*4)
        self.assertEqual(pred["transcript"].tolist(),pred["short"].tolist())

    def test_invalid_oracle(self):
        d={k:[0,1] for k in ORDER}
        for bad in ([(1,[1])],[(1,[1]),(1,[0,1])],[(3,[0,1])]):
            with self.assertRaises(ValueError):
                oracle(d,[0,1],bad)
        with self.assertRaises(ValueError):
            oracle(d,[14,1],[(2,[0,1])])
        with self.assertRaisesRegex(ValueError,"nested"):
            verify_tree(dict(d,local=[0,0]))

    def test_bindings(self):
        self.assertEqual(sha256((HERE/"ALIAS_PLAN.md").read_bytes()).hexdigest(),PLAN)
        self.assertEqual(sha256((HERE/"workflow_score.json").read_bytes()).hexdigest(),PREVIOUS)
        summary=json.loads((HERE/"alias_score.json").read_bytes())
        for name,pin in summary["files"].items():
            self.assertEqual(sha256((HERE/name).read_bytes()).hexdigest(),pin)
        for r in summary["panels"].values():
            self.assertEqual(F(r["upper"]["transcript"]["coverage"]),0)
            self.assertEqual(r["means"]["transcript_only"],r["means"]["flat"])
            self.assertEqual(r["means"]["transcript"],r["means"]["short"])


if __name__=="__main__":
    unittest.main()
