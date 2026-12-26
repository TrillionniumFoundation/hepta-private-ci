import unittest

import numpy as np

from tele_data import project
from workflow_eval import measure, Q
from workflow_fit import act, GATES


class TestWorkflow(unittest.TestCase):
    @staticmethod
    def example():
        y = np.array([0,0,1,2,3,14])
        d = np.array([0,2,1,0,5,6])
        groups = {k:((len(i),i),) for k,i in
                  (("full",np.arange(6)),("tools",np.arange(2,6)),("reply",np.arange(2)))}
        return y,d,groups

    def test_name_gap_includes_outside(self):
        r = measure(*self.example())
        self.assertEqual((r["hits"],r["binary_hits"],r["wrong_name"]),(2,4,2))
        self.assertEqual((r["miss"],r["false_tool"],r["right_tool"]),(1,1,1))
        self.assertEqual((r["tools"],r["gate_tools"]),(Q(1,4),Q(3,4)))
        self.assertEqual((r["full"],r["binary"],r["reply"]),(Q(1,3),Q(2,3),Q(1,2)))

    def test_no_outside_prediction(self):
        y,d,g = self.example()
        d[-1] = 14
        with self.assertRaisesRegex(ValueError,"actions"):
            measure(y,d,g)

    def test_ties_and_no_reselection(self):
        x,raw = np.zeros((2,24),np.int64),np.zeros((2,65),np.int64)
        x[1,0] = raw[1,0] = 1
        heads = {k:np.ones(65 if k=="raw" else 24,np.int64) for k in GATES}
        heads.update(flat=np.zeros((65,14),np.int64),tool=np.zeros((65,13),np.int64))
        v = act(x,raw,heads)
        self.assertEqual(v["flat"].tolist(),[0,0])
        self.assertEqual(v["tool"].tolist(),[1,1])
        for k in GATES:
            self.assertEqual(v[k].tolist(),[0,1])

    def test_user_side_tool_is_not_a_label(self):
        def call(name):
            return dict(name=name)
        ep = dict(task_id="public-a",trial=1,reward_info=dict(reward=1),messages=[
            dict(role="user",tool_calls=[call("disable_roaming")]),
            dict(role="tool",requestor="user"),dict(role="assistant"),
            dict(role="user",content="help"),dict(role="assistant",tool_calls=[
                call("enable_roaming"),call("resume_line")]),
            dict(role="tool",requestor="assistant"),dict(role="assistant")])
        a = list(project(ep,"o4"))
        self.assertEqual([r.y for r in a],[2,0])
        ep["trial"] = 2
        b = list(project(ep,"o4"))
        self.assertEqual([r.x for r in a],[r.x for r in b])
        self.assertTrue({r.sample for r in a}.isdisjoint(r.sample for r in b))


if __name__=="__main__":
    unittest.main()
