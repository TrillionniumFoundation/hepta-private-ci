from fractions import Fraction as F
from unittest import TestCase
import json
from ..direct_flight.simulator import digest
from .run import HERE,SOURCE,ROLES,KEYS,LAWS,lock
from .report import charges


class Recorded(TestCase):
    def test_agreement(self):
        data,prior = [json.loads((d/"results.json").read_bytes()) for d in (HERE,SOURCE)]
        self.assertEqual(data["prior"],digest(prior))
        self.assertEqual(data["source"],lock())
        for role in ROLES:
            for key in KEYS:
                for view in ("clock","sizes"):
                    for cut,cases in data[role][key][view].items():
                        for part,obs in cases.items():
                            before = prior[role][key][view][cut][part]
                            count = 16 if part=="fit" else 1
                            cost = obs["cost"]
                            self.assertEqual(cost["rows"],count)
                            self.assertEqual(cost["reset_echo"],2*count)
                            self.assertEqual(cost["notice"][0],cost["notice"][2]*count)
                            self.assertEqual(cost["resync"],cost["bank"]+cost["notice"][2])
                            for i,law in enumerate(LAWS):
                                ref = F(before["robust"][0][i])
                                row = obs["laws"][i]
                                for mean,var,lo,hi,lost in row["measures"]:
                                    self.assertEqual(F(mean),ref)
                                    self.assertLessEqual(F(lo),ref)
                                    self.assertLessEqual(ref,F(hi))
                                    self.assertGreaterEqual(F(var),0)
                                    self.assertTrue(0<=F(lost)<=1)
                                self.assertLessEqual(F(row["public_phase"][0]),ref)
                                self.assertGreaterEqual(F(row["public_phase"][1]),ref)
                                v = charges(obs,i)
                                self.assertLessEqual(v["phase_revealed"],v["warm"][2])
