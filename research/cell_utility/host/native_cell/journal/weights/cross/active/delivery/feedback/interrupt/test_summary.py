"""Reconcile the paired service, native controls and callback accounting."""
import json
from pathlib import Path
import unittest

HERE = Path(__file__).parent


def rows():
    return json.loads((HERE/"results.json").read_text())


def work(data):
    if not isinstance(data, dict):
        return data
    return {k: work(v) for k, v in data.items() if k != "ns" and not k.endswith("_ns")}


class Audit(unittest.TestCase):
    def test_exact_work(self):
        study = rows()
        prior = json.loads((HERE.parent/"visible"/"results.json").read_text())["approved"]["peer"]
        reference = work(study["arms"]["before"])
        self.assertEqual(reference, work(prior))
        current = work(study["arms"]["resume"])
        native = current.pop("native")
        self.assertEqual(current, reference)
        self.assertEqual(native, dict(interruptions=60, complete_but_pending=60,
                                      approvals=60, resumes=60, checked=60, projected=48))
        self.assertEqual(study["pairs"]["n"], 24)

    def test_approvals(self):
        cases = rows()["controls"]
        self.assertEqual(len(cases), 12)
        for key, row in cases.items():
            calls, agent = row["native"], row["agent"]
            n = agent.get("actual", 0)
            self.assertEqual(calls["interruptions"], calls.get("rejections", 0)+
                             calls.get("approvals", 0))
            self.assertEqual(calls["interruptions"], calls.get("dropped", 0)+calls.get("resumes", 0))
            self.assertEqual(n, agent.get("callbacks", 0))
            self.assertEqual(n, calls.get("approvals", 0)-calls.get("dropped", 0))
            self.assertEqual(agent.get("learned", 0), 0)
            self.assertEqual(agent["blocked"], 1)
            if calls.get("apparent_final"):
                self.assertEqual(calls["synthetic_outputs"], calls["interruptions"])
                self.assertEqual(calls["absent"], calls["rejections"])
                self.assertEqual(agent.get("served", 0), 0)
        self.assertEqual(cases["repeat_proposal"]["native"]["absent"], 2)
        self.assertEqual(cases["deny_second"]["agent"]["actual"], 1)
        self.assertEqual(cases["withdraw_terminal"]["agent"]["served"], 1)
        self.assertEqual(cases["missing_receipt"]["native"]["incomplete"], 1)


if __name__ == "__main__":
    unittest.main()
