from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
import unittest

from nine_capacity import SUPPORT,original,reference
from nine_effects import LIMIT,audit,load,necessary


class Effects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record=audit()
        cls.lookup={name:v for name,*v in cls.record["groups"]}

    def test_sample_and_capacity(self):
        self.assertEqual(json.loads(Path(__file__).with_name("nine_effects.json").read_bytes()),self.record)
        self.assertEqual(len(self.lookup),216)
        self.assertEqual(len(self.record["within_only"]),23)
        self.assertEqual(max(Counter(tuple(x.split()[2:]) for x in self.record["within_only"]).values()),4)
        self.assertEqual(sum(x["nonpositive"] for x in self.record["totals"].values()),191)
        self.assertEqual(sum(x["exceeds"] for x in self.record["totals"].values()),2)
        self.assertEqual(self.lookup["iid learned analytic_terminal e6"],[594845,5515239,None,None])
        self.assertEqual(self.lookup["iid independent analytic_terminal e6"],[938583,6299528,None,None])
        for name,(mean,risk,calls,tighter) in self.lookup.items():
            if name.endswith(" analytic_terminal e6"):
                self.assertIsNone(calls)
            if name.startswith("pooled ") and risk is not None:
                self.assertGreaterEqual(tighter,risk)
            else:
                self.assertIsNone(tighter)

    def test_integer_boundary(self):
        self.assertIsNone(necessary(F(0),F(1)))
        self.assertIsNone(necessary(-F(1),F(1)))
        self.assertEqual(necessary(F(1),F(1)),2)
        self.assertEqual(necessary(F(1,LIMIT-1),F(1)),LIMIT)
        self.assertEqual(necessary(F(1,LIMIT-1)-F(1,10**30),F(1)),LIMIT+1)
        with self.assertRaises(ValueError):
            necessary(0.001,F(3))

    def test_actual_engine_capacity(self):
        m=reference()
        config=original(m)[1]["binding"]
        for n in (LIMIT,LIMIT+1):
            def engine():
                return m.NineReadoutPairStatistics(
                    SUPPORT,expected_pairs=n,
                    evidence_scope=config["evidence_scope"],candidate_eta=m.COHORT_ETA_TEXT,
                    candidate_bindings=config["candidate_bindings"])
            if n==LIMIT:
                self.assertEqual(engine().expected_pairs,LIMIT)
            else:
                with self.assertRaisesRegex(ValueError,"EXPECTED_PAIRS"):
                    engine()

    def test_48_direct_counts_match_unsubtracted_exact_intervals(self):
        public=load("NINE_RESULT_SUMMARY.public")
        for row in public["empirical_baseline_comparisons"]:
            c=row["cohort"]
            ns=self.lookup[" ".join((c,row["law"],row["candidate"],"e6"))]
            for n,k in zip(ns[:3],("mean","risk","calls"),strict=True):
                gain=F(row["improvement_intervals"][k][1])
                cap=F(self.record["minimum_effect_at_limit"][c][k])
                if n is None:
                    self.assertLessEqual(gain,0)
                else:
                    self.assertGreater(gain,0)
                    self.assertLess((n-2)*gain,cap*(LIMIT-1))
                    self.assertGreaterEqual((n-1)*gain,cap*(LIMIT-1))

    def test_two_atom_parent_grid_lemma(self):
        # Sweep mass across the 1/20 quantile boundary, including a tie.
        delta=F(1,1<<38)
        for parent_mass in (F(0),F(1,40),F(1,20),F(1,10),F(1)):
            def objective(t):
                return t+20*((1-parent_mass)*max(-1-t,0)+parent_mass*max(1-t,0))
            cvar=min(objective(-1),objective(1))
            best=min(objective(t+delta) for t in (-1,1))
            self.assertTrue(cvar<=best<=cvar+delta)


if __name__=="__main__":
    unittest.main()
