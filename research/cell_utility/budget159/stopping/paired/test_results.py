import unittest
from fractions import Fraction as F

from .run import HERE,read,pin


class Study(unittest.TestCase):
    def test_lock(self):
        lock,report = read(HERE,"choices.json"),read(HERE,"results.json")
        for k,v in lock["source"].items():
            self.assertEqual(v,pin((HERE/k).read_bytes()))
        self.assertEqual(lock["overlap"],dict(common=0,extra=36768,previous=656,unique=4096))
        self.assertEqual(pin((HERE/"choices.json").read_bytes()),report["choices"])
        self.assertFalse(report["passed"])
        r = report["coverage"]["arms"]["primary"]
        self.assertEqual((r["selected"],r["whole_task_inside"],r["changed_cut"]),(504,380,3))
        self.assertEqual((r["violation"],r["violation_cut"]),(0,0))
        self.assertLess(F(lock["max_reconciled_mass"]),F(1,10**13))

    def test_residual(self):
        report = read(HERE,"results.json")
        for k,r in read(HERE,"residual.json").items():
            self.assertEqual(list(r["distinct_rows"]),["279"])
            self.assertGreater(F(r["common_lower_mass_at_least"]),F(1,20))
            self.assertEqual(r["risk_difference"],0)
            diff = {key:F(value) for key,value in r["exact"].items()}
            self.assertEqual(diff["calls"],-F(3,4096))
            self.assertLess(abs(diff["mean"]+diff["fees"]),F(1,10**16))
            self.assertEqual(diff["J"],diff["mean"]-diff["calls"]/100)
            self.assertEqual(r["omission_probability_lower"],float(F(4095,4096)**4096))
            study = report["law"][k]["changes"]
            self.assertTrue(study["primary"]["passed"])
            self.assertFalse(study["primary_cut"]["passed"])
            self.assertEqual(study["primary_cut"]["paired"][0],0)
