"""Regression checks including individual counterexamples to each joint criterion."""
import unittest
from wide_audit import read,validate


class Certificate(unittest.TestCase):
    def setUp(self):
        self.data=read()

    def test_outcome(self):
        self.assertEqual(validate(**self.data),dict(panels=[("A0","four"),("A0","six"),("B0","b")],
            quality_and_speed=["B0"],all=False))

    def test_pair_mutation(self):
        row=self.data["scores"]["cases"]["A3"]["panels"]["six"]["clean"]
        for d,k,v in [(row,"gate",True),(row,"active_clusters",1),(row["hits"],"edit",20000),
                      (row["effects"]["bp"],"tail","1"),(row["effects"]["bp"],"ties",0),
                      (row["effects"]["bp"],"lost",0)]:
            old=d[k]
            d[k]=v
            with self.assertRaises(ValueError):
                validate(**self.data)
            d[k]=old

    def test_timing_mutation(self):
        t=self.data["bench"]["cases"]["A0"]
        t["faster"]=True
        with self.assertRaises(ValueError):
            validate(**self.data)
        t["faster"]=False
        t["median_ns"]["edit"][0]+=1
        with self.assertRaises(ValueError):
            validate(**self.data)

    def test_partial_rerun(self):
        self.data["scores"]["cases"]["C10"]["first256"]["edit"]="mismatch"
        with self.assertRaises(ValueError):
            validate(**self.data)
        del self.data["bench"]["cases"]["C10"]
        with self.assertRaises(ValueError):
            validate(**self.data)
