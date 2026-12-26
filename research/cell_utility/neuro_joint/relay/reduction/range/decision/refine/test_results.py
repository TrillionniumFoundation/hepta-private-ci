import json
from unittest import TestCase

from .lock import HERE
from .scoring import VARIANTS,gates


class RefinedTrials(TestCase):
    def test_prices(self):
        a = json.loads((HERE/"results.json").read_text())
        old = json.loads((HERE.parent/"results.json").read_text())
        for seed,report in a["seeds"].items():
            for k,widths in VARIANTS.items():
                q = report[k]
                self.assertEqual(q["initial_requests"],old["seeds"][seed]["interval"]["requests"])
                self.assertEqual(q["initial_triggered_errors"],q["initial_errors"])
                self.assertEqual(q["max_rounds"],len(widths)*2+3)
                active = q["initial_requests"]
                debit = bitmap = 35*q["steps"]
                previous = q["steps"]
                for bits,t in zip(widths,q["stages"],strict=True):
                    self.assertEqual(t["active"],active)
                    self.assertEqual(t["bits"],bits)
                    self.assertEqual(t["bitmap"],7*((previous+7)//8))
                    debit += 7*active*(1+(5*bits+7)//8)
                    bitmap += t["bitmap"]+t["reply"]
                    previous,active = active,t["after"]
                self.assertEqual(q["exact"],active)
                self.assertEqual(q["payload"],debit+287*active)
                self.assertEqual(q["bitmap_payload"],bitmap+7*((previous+7)//8)+280*active)
        self.assertEqual(a["gates"],gates(a["seeds"]))
