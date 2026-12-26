from fractions import Fraction as F
import json
import os
from pathlib import Path
import unittest

import numpy as np
import expand_score as s
from expand_score import e

HERE = Path(__file__).resolve().parent


class Prefix(unittest.TestCase):
    def test_cold_history(self):
        def sample(second):
            return dict(task_id="mock",trial=0,reward_info={"reward":0},messages=[
                dict(role="assistant",tool_calls=[dict(name="new_one")]),
                dict(role="tool",requestor="assistant"),
                dict(role="assistant",tool_calls=[dict(name=second)]),
                dict(role="tool",requestor="assistant"),dict(role="assistant")])
        a,b = (list(e.project(sample(n),"gpt")) for n in ("new_two","new_three"))
        self.assertEqual(len(a),2)
        self.assertNotEqual(a[0].name,b[0].name)
        self.assertTrue(np.array_equal(e.matrix(a[:1]),e.matrix(b[:1])))
        self.assertEqual(a[0].novel_last,e.bin_name("new_one"))
        self.assertEqual(a[0].novel_seen,1<<e.bin_name("new_one"))
        self.assertEqual(a[1].novel_last,e.bin_name("new_two"))
        self.assertEqual(a[1].name,"reply")
        self.assertTrue(not a[0].step.success)

    def test_tool_requestor(self):
        ep = dict(task_id="mock",trial=1,reward_info={"reward":1},messages=[
            dict(role="user",tool_calls=[dict(name="x")]),
            dict(role="tool",requestor="user"),dict(role="assistant"),
            dict(role="user",content="phone"),dict(role="assistant")])
        rows = list(e.project(ep,"o4"))
        self.assertEqual((len(rows),rows[0].novel_seen),(1,0))

    def test_exact_float(self):
        rng = np.random.default_rng(1234)
        x = rng.integers(0,2,(2048,193),dtype=np.int64)
        w = rng.integers(-8*e.t.prefix.Q,8*e.t.prefix.Q,(193,41),dtype=np.int64)
        w[:,2] = w[:,1]
        self.assertTrue(np.array_equal(s.fit_out(x,w),(x@w).argmax(1)))
        w[0,0] = 8*e.t.prefix.Q+1
        with self.assertRaises(ValueError):
            s.fit_out(x,w)


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = json.loads((HERE/"expand_score.json").read_bytes())

    def test_grids(self):
        lock = json.loads((HERE/"expand_lock.json").read_bytes())
        self.assertEqual(len(lock),96)
        for key,model in lock.items():
            self.assertEqual(len(model["weights"]),3)
            self.assertEqual(sum(model["per_teacher"]),model["count"])
            self.assertEqual(model["vocabulary"],14+model["new"])
            self.assertLessEqual(model["bins"],model["new"])
            self.assertLessEqual(model["outside"],model["count"])

    def test_conservation(self):
        self.assertTrue(all(self.table["primary"].values()))
        old_totals,new_totals = [],[]
        for k,v in self.table["sets"].items():
            active = v["support"]["active"]
            (new_totals if active else old_totals).append(v["support"]["n"])
            for rows in v["values"].values():
                metric = {m:dict(zip(self.table["fields"],map(F,w),strict=True)) for m,w in rows.items()}
                self.assertEqual(metric["declared"],metric["forced" if active else "old"])
                for method,z in metric.items():
                    self.assertEqual(z["hits"],metric["old"]["hits"]+z["fixed"]-z["lost"])
                    self.assertTrue(0<=z["out_hits"]<=z["out_known"]<=v["support"]["unknown"])
                    self.assertLessEqual(z["changed"],z["invoked"] if method!="old" else 0)
                self.assertEqual(metric["history"]["invoked"],v["support"]["after"])
        self.assertEqual((sum(old_totals),sum(new_totals)),(48323,49163))

    @unittest.skipUnless(all(os.getenv(k) for k in ("TELE","WF72","MODES72")),"requires 18 public archives")
    def test_reproduce(self):
        self.assertEqual(self.table,s.run(*(Path(os.environ[k]) for k in ("TELE","WF72","MODES72"))))


if __name__=="__main__":
    unittest.main()
