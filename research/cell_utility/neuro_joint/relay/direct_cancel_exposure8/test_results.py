from hashlib import sha256
import json
from unittest import TestCase
from .run import HERE,lock
from .ledger import (UNIT,BYTE,FACTOR,INDICES,ROUTES,PRIMARY_ID,LOCAL,RING,
                     BASE_IDS,SCALE,LAWS)


class Test(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = (HERE/"audit.json").read_bytes()
        cls.audit = json.loads(cls.data)
        cls.result = json.loads((HERE/"results.json").read_bytes())
        cls.legacy = json.loads((HERE.parent/"direct_cancel_shift8/results.json").read_bytes())

    def test_exposure(self):
        self.assertEqual(self.audit["source"],lock())
        self.assertEqual(self.result["audit"],sha256(self.data).hexdigest())
        self.assertEqual(self.result["tags"],ROUTES)
        seen = dict()
        for case,row in self.audit["records"].items():
            v = row["stats"]
            self.assertEqual(v["released"]+v["after_last_barrier"],v["purchases"])
            self.assertEqual(v["released"],v["used_at_least_once"]+v["never_used"])
            self.assertEqual(v["available_pairs"],7*v["released"])
            self.assertLessEqual(v["used_pairs"],v["available_pairs"])
            self.assertGreaterEqual(v["used_pairs"],v["used_at_least_once"])
            seen[case] = v["purchases"]
        self.assertEqual(sum(seen.values()),22208)
        self.assertEqual(sum(v["stats"]["available_pairs"] for v in self.audit["records"].values()),155372)

    def test_intervals(self):
        scenarios = self.result["scenarios"]
        for label,row in scenarios.items():
            earlier = self.legacy["evaluation"]["scenarios"][label]
            self.assertEqual(set(row["models"]),set(LAWS))
            for law,v in row["models"].items():
                n = earlier["groups"]["total"]
                if law!="stratified":
                    self.assertEqual(sum(v["signs"]),n)
                else:
                    self.assertIsNone(v["signs"])
                base = [v["paid"][INDICES.index(i)] for i in BASE_IDS]
                self.assertEqual(v["paid_min"],[min(t) for t in zip(*base,strict=True)])
                for k,i in enumerate(INDICES):
                    lo,hi = v["paid"][k]
                    self.assertTrue(lo<=hi<=lo+2*n)
                    self.assertEqual(v["upper"][k]-v["lower"][k],0 if k==len(INDICES)-1 else n)
                    extra = earlier["bytes"][i]-earlier["bytes"][PRIMARY_ID]
                    self.assertEqual(lo-v["matched"][k][0],extra*(SCALE//100000))

    def test_cost(self):
        j,l = INDICES.index(PRIMARY_ID),INDICES.index(LOCAL)
        for name,row in self.result["scenarios"].items():
            previous = self.legacy["evaluation"]["scenarios"][name]
            v = row["observed"]
            for k,i in enumerate(INDICES):
                total = 2*previous["groups"]["total"]*UNIT
                self.assertEqual(v["net"][k],total-previous["total_cost"][i])
                self.assertEqual(v["gross"][k],total-FACTOR*previous["loss"]["total"][i])
            self.assertEqual(v["gross_threshold"],[v["charge"][j],v["gross"][j]])
            self.assertEqual(v["byte_threshold"],[v["matched"][l],UNIT*v["extra_bytes"]])
            self.assertEqual(v["unit_threshold"],[v["extra_bytes"]*BYTE,v["matched"][l]])
            self.assertEqual(v["free_calendar"],previous["free_calendar"])
