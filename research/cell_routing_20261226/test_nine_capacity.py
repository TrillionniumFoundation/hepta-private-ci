from fractions import Fraction as F
import json
from pathlib import Path
import unittest

from nine_capacity import audit

ROOT=Path(__file__).resolve().parent


class Limits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.current=audit()

    def test_frozen_records(self):
        self.assertEqual(self.current,json.loads((ROOT/"nine_capacity.json").read_bytes()))
        self.assertEqual(self.current["negative"],dict(calls=216,mean=216,risk=216,J=216))
        self.assertEqual(F(self.current["equal_calls_cap_at_512"]),-F(560,511))

    def test_endpoint_inequality(self):
        self.assertEqual(set(self.current["cohorts"]),{"iid","ood","pooled"})
        for row in self.current["cohorts"].values():
            gap=F(row["support"])-F(row["eta"])
            tick=F(row["threshold"])-F(row["support"])
            self.assertLess(0,gap)
            self.assertLessEqual(0,tick)
            self.assertLess(tick,F(1,1<<38))
            for key,value in row["caps"].items():
                n=int(key)
                self.assertEqual(F(value),gap*(1-F(2800,3*(n-1)))+tick-F(1,1<<38))
                self.assertEqual(F(value)<0,n<935)
            self.assertEqual(row["covered"],72)
            self.assertEqual(row["necessary"],935)

    def test_extreme_numeric_control_is_not_an_actor(self):
        for n in (934,935):
            row=json.loads((ROOT/f"nine_{n}.json").read_bytes())
            self.assertTrue(row["component_only"])
            self.assertEqual(row["actual_models_run"],0)
            self.assertEqual(row["actual_worlds"],0)
            self.assertEqual(row["count"],n)
            self.assertEqual(row["coordinates"],109080)
            self.assertEqual(row["passes"],dict(equal=0,opposite=48 if n==935 else 0))
            self.assertEqual(set(row["opposite"]),set(self.current["cohorts"]))
            for k,record in row["opposite"].items():
                risk=F(record["risk"])
                self.assertEqual(risk>0,n==935)
                bound=F(self.current["cohorts"][k]["caps"][str(n)])
                self.assertLessEqual(risk,bound)
                self.assertGreater(risk,bound-F(1,100000))


if __name__=="__main__":
    unittest.main()
