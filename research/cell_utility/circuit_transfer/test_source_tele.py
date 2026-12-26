from fractions import Fraction as F
from hashlib import sha256
import json
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from contextlib import redirect_stderr
from io import StringIO

import numpy as np

import source_tele as s


HERE = Path(__file__).resolve().parent


class Telecom(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = (HERE/"source_tele_detail.json").read_bytes()
        cls.result = json.loads((HERE/"source_tele.json").read_bytes())
        if sha256(data).hexdigest()!=cls.result["details"]:
            raise ValueError("detail binding")
        cls.detail = json.loads(data)
        cls.summary = cls.result["summary"]

    def test_labels_do_not_enter_prediction(self):
        inputs = [SimpleNamespace(x=(0,1)+(0,)*62,y=14),SimpleNamespace(x=(1,0)+(0,)*62,y=-1)]
        h = np.zeros((2,65,14),np.int64)
        h[:,1,4] = 2
        h[:,0,7] = 2
        self.assertEqual(s.decisions(inputs,h).tolist(),[4,7])

    def test_prior_fits(self):
        lock = json.loads((HERE/"source_tele_lock.json").read_bytes())
        for topic,n in zip(s.td.TOPICS,(387,278,157)):
            w = lock[topic]["readouts"]
            self.assertEqual(len(w),37)
            self.assertEqual(w["joint"]["teachers"],[n]*4)
            for i in range(4):
                self.assertEqual(sum(w["mix"+str(j)]["teachers"][i] for j in range(4)),n)

    def test_action_conservation(self):
        columns = self.detail["columns"]
        self.assertEqual(columns,list(s.METRICS))
        for group,items in self.detail["data"].items():
            self.assertEqual(len(items),12 if group=="core" else 6)
            self.assertEqual(len({(x[0],x[1]) for x in items}),len(items))
            for _,__,support,scores in items:
                ref = F(scores["own/any/plain"][columns.index("hits")])
                for cells in scores.values():
                    z = dict(zip(columns,map(F,cells),strict=True))
                    self.assertEqual(z["hits"],ref+z["corrected"]-z["lost"])
                    self.assertEqual(z["wrong_tool"]+z["hits"]+support["false"]+
                                     support["miss"],support["rows"])
                    self.assertLessEqual(z["hits"]+support["outside"],support["rows"])

    def test_grouping(self):
        self.assertEqual(len(self.summary),9)
        core = self.summary["core"]
        self.assertEqual(core["support"]["rows"],37166)
        self.assertEqual(core["support"]["outside"],146)
        self.assertTrue(core["passed"])
        self.assertFalse(core["topics"]["mms_issue"]["passed"])
        for tag in ("full","equal"):
            for metric in ("balanced","tools"):
                values = [F(r["gaps"][tag][metric]["mean"]) for r in core["topics"].values()]
                self.assertEqual(sum(values)/3,F(core["gaps"][tag][metric]["mean"]))
        self.assertEqual([i for i in self.detail["data"]["core"] if i[1] in ("gpt","o4")],
                         self.detail["data"]["ordinary_default"])

    def test_contrasts(self):
        for label,entry in self.summary.items():
            reference = entry["scores"]
            for tag,(base,proposal) in s.CONTRASTS.items():
                for k in ("balanced","tools"):
                    self.assertEqual(F(reference[proposal][k])-F(reference[base][k]),
                                     F(entry["gaps"][tag][k]["mean"]))
            for name in ("hits","tools","balanced","wrong_tool"):
                self.assertEqual(F(reference["rotation"][name]),
                                 sum(F(reference["mix"+str(i)][name]) for i in range(4))/4)

    @unittest.skipUnless(all(os.getenv(k) for k in ("TELE","WF72","MODES72")),"requires 18 public files")
    def test_reproduce(self):
        with redirect_stderr(StringIO()):
            summary,details = s.run(*(Path(os.environ[k]) for k in ("TELE","WF72","MODES72")))
        summary["details"] = sha256(s.encode(details)).hexdigest()
        self.assertEqual(s.encode(details),(HERE/"source_tele_detail.json").read_bytes())
        self.assertEqual(s.encode(summary),(HERE/"source_tele.json").read_bytes())


if __name__=="__main__":
    unittest.main()
