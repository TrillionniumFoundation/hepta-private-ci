import json
import unittest
from unittest.mock import patch

import numpy as np

from .freeze import HERE, empty_audit, fit, matrix, project
from .score import decide, evaluate, extract, metrics, readout


def episode(*msgs):
    return {"task_id": "test", "trial": 1, "messages": list(msgs)}


class Transfer(unittest.TestCase):
    def test_no_future_or_content(self):
        a = dict(role="assistant", tool_calls=[dict(name="add", arguments="value")])
        u = dict(role="user", content="x")
        r = dict(role="assistant", content="y")
        x, y = list(project(episode(u,a,u,r), empty_audit()))[0]
        z, t = list(project(episode(dict(u,content="change"),r), empty_audit()))[0]
        self.assertEqual((len(x), x, y, t), (64,z,1,0))

    def test_user_tool_and_unknown(self):
        rows, _, audit = extract([episode(dict(role="user",tool_calls=[dict(name="add")]),
            dict(role="tool"), dict(role="assistant"), {},dict(role="assistant"))])
        self.assertEqual((len(rows), rows[0][0][:3], audit["unscored_assistant"],
                          audit["user_invocations"], audit["null_role"]), (1,(1,1,0),1,1,1))

    def test_no_duplicates(self):
        with self.assertRaises(ValueError):
            extract([episode(), episode()])

    def test_cpu_crosscheck(self):
        rows = list(project(episode(dict(role="user"), dict(role="assistant")), empty_audit()))
        x,_ = matrix(rows)
        with self.assertRaises(ValueError):
            fit(rows, True)
        with patch(__package__ + ".score.native", return_value={"logits":[[1,1]]}):
            with self.assertRaises(ValueError):
                readout("fake", fit(rows, False), x)

    def test_ties_and_equal_weight(self):
        pred = decide(np.array([[2,2],[0,2],[2,0]]))
        result = evaluate(dict(tie=pred, pooled=np.array([0,1,1])),np.array([0,1,0]),
                          np.array([0,0,1]), ["a","b","b"])["tie"]
        self.assertEqual((result["correct"], result["equal_task"], result["delta"],
                          result["balanced_accuracy"]), (2,.5,-.25,.75))
        self.assertIsNone(metrics(np.zeros(1),np.zeros(1))["tool_precision"])

    def test_committed_results(self):
        data = json.loads((HERE / "results.json").read_bytes())
        self.assertEqual(len({a["exposure"] for a in data.values()}), 1)
        for v in data.values():
            for r in v["results"].values():
                self.assertEqual(r["steps"], r["after_tool"]["steps"]+r["after_user"]["steps"])
                self.assertEqual(r["win"] + r["tie"] + r["loss"], v["audit"]["scored_tasks"])
