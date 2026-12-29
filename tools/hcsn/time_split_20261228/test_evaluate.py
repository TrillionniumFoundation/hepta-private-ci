"""Clock and separation controls using small in-memory sequences."""
import unittest

from .evaluate import H, advise, estimate, evaluate, METHODS, partitions


class TimeSplitTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            dict(s=i,j=j,run=i*100+j,now=100*i+j,next=100*i+j+1,
                 p=dict.fromkeys(METHODS, .8 if j%2 else .2),y=j%2)
            for i in range(6) for j in range(8,108)]
        self.keys = {k:H(k) for k in METHODS}

    def test_score_label_changes_cannot_enter_advice(self):
        for mode in (True,False):
            before = evaluate(self.rows,mode,self.keys)
            known = {r["run"] for _,b in partitions(self.rows,mode) for r in b}
            altered = [dict(r,y=1-r["y"]) if r["run"] in known else r for r in self.rows]
            after = evaluate(altered,mode,self.keys)
            for k in METHODS:
                first, second = (result["methods"][k] for result in (before,after))
                self.assertEqual(first["decisions"],second["decisions"])
                self.assertEqual(first["tables"],second["tables"])
                self.assertLess(first["brier"],second["brier"])

    def test_touching_timestamps_rejected(self):
        a,b = partitions(self.rows,False)[0]
        b[0]["now"] = a[-1]["next"]
        with self.assertRaises(ValueError):
            partitions(self.rows,False)

    def test_missing_support_and_time_reversal(self):
        table = estimate(self.rows[:4], "dense")
        events = [(0,1,1,10,.9)]
        self.assertEqual(advise(table, events, "dense", self.keys["dense"])[0], "-")
        with self.assertRaises(ValueError):
            advise(table, events + [(0,2,2,9,.1)], "dense", self.keys["dense"])
