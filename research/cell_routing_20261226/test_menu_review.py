from fractions import Fraction as F
from pathlib import Path
import unittest

import numpy as np

from massive_data import checked
from massive_panel import body
from menu_inputs import public,receive,second
from menu_review import RESULT,TIMES,run
from menu_trial import study


ROOT=Path(__file__).resolve().parent


class Replication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results=checked(ROOT/"menu_study.json",RESULT)
        cls.pins=cls.results["observations"]

    def test_identical_reports(self):
        self.assertEqual(study(self.pins),self.results)
        self.assertEqual(body(run())+b"\n",(ROOT/"menu_review.json").read_bytes())

    def test_observation_identity_and_overlaps(self):
        d,_=public()
        expected=np.array(d["labels"][0])
        task=second(self.pins)
        correct=[]
        for j,k in enumerate("sqm"):
            doc=checked(ROOT/f"clinc_{k}.json",self.pins[k])
            a,ns=receive(k,doc,d["owners"])
            self.assertEqual(len(doc["rows"]),450)
            self.assertGreater(ns,0)
            win=a==expected
            np.testing.assert_array_equal(win,(task.sources&(1<<j))!=0)
            correct.append(win)
            for i in range(11):
                self.assertEqual(doc["metadata"]["offsets"][i][0],0)
            doc["rows"][-1][1]+=1
            with self.assertRaisesRegex(ValueError,"sealed"):
                receive(k,doc,d["owners"])
        self.assertEqual(list(np.sum(correct,axis=1)),[27,152,39])
        self.assertEqual(int(np.any(correct,axis=0).sum()),215)
        self.assertTrue((task.y[task.sources==0]==-1).all())

    def test_no_quality_timing_claim(self):
        r=self.results
        panels=[r["massive"]["seen"],r["massive"]["new"],r["clinc"]["test"]]
        self.assertEqual([p["effects"]["bp"]["gain"] for p in panels],[-12,-30,-39])
        self.assertEqual(r["decision"],dict(quality=False,sign_support=False))
        for p in panels:
            self.assertGreater(F(p["effects"]["bp"]["tail"]),F(1,60))
        b=checked(ROOT/"menu_bench.json",TIMES)
        for key in ("A","B"):
            self.assertEqual(r["checks"][key]["states"],128)
            self.assertTrue(b[key]["faster"])
        self.assertFalse(r["decision"]["quality"] and all(x["faster"] for x in b.values()))


if __name__=="__main__":
    unittest.main()
