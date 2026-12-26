import json
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from ......model import initialize
from . import protocol
from .lock import HERE
from .scoring import BATCH,RATES,gates


class BudgetReport(TestCase):
    def test_totals(self):
        record = json.loads((HERE/"results.json").read_text())
        previous = json.loads((HERE.parent/"results.json").read_text())
        self.assertEqual(record["gates"],gates(record["seeds"]))
        self.assertTrue(record["gates"]["passed"])
        self.assertEqual(record["worst"],protocol.packet_ceiling(BATCH,BATCH,BATCH))
        example = record["hypothetical"].copy()
        value = example.pop("bytes")
        self.assertEqual(value,protocol.conditional_cap(**example))
        for s,trial in record["seeds"].items():
            old = previous["seeds"][s]["byte"]
            self.assertEqual(trial["widths"]["byte"]["pending"],old["exact"])
            for q in RATES:
                result = trial["rates"][str(q)]
                real = result["real"]
                self.assertEqual(real["first"],old["initial_requests"])
                self.assertEqual(real["abstain"],sum(z["abstain"] for z in real["classes"].values()))
                for panel in (real,*result["stress"].values()):
                    n = panel["steps"]
                    self.assertLessEqual(panel["debit"],q*n)
                    self.assertLessEqual(panel["peak_debit"],q*BATCH)
                    self.assertEqual(panel["coverage"],(n-panel["abstain"])/n)
                    self.assertEqual(panel["abstain"],panel["first"]-panel["refined"]+
                                     panel["remaining"]-panel["exact"])
                for kind in ("ties","repeated"):
                    stress = result["stress"][kind]
                    _,m = protocol.reserve(BATCH,q*BATCH)
                    k = min(m,(q*BATCH-protocol.packet_ceiling(BATCH,m,0))//280)
                    self.assertEqual(stress["debit"],protocol.packet_ceiling(BATCH,m,k))
                    self.assertEqual(stress["abstain"],BATCH-k)

    def test_missing(self):
        p = initialize(75,2,True,dtype=np.float64)
        v = np.zeros((8,512,5))
        with patch.object(protocol,"encode",return_value=(b"",0)),self.assertRaises(ValueError):
            protocol.run(v,np.ones(8),p,360*512)
        with patch.object(protocol,"receive",side_effect=TimeoutError),self.assertRaises(TimeoutError):
            protocol.run(v,np.ones(8),p,360*512)
