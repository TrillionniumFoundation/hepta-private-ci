import json
from unittest import TestCase

from ..protocol import reserve
from .lock import HERE
from .protocol import guarantee
from .scoring import BATCH,RATES,gates,panels


class FloorReport(TestCase):
    def test_report(self):
        outcome = json.loads((HERE/"results.json").read_text())
        old = json.loads((HERE.parent/"results.json").read_text())
        self.assertEqual(outcome["gates"],gates(outcome["seeds"]))
        for s,group in outcome["seeds"].items():
            self.assertEqual(set(group),{"spread","chronological"})
            for results in group.values():
                for q in RATES:
                    new = results[str(q)]
                    prior = old["seeds"][s]["rates"][str(q)]
                    for actual,prev in zip(panels(new),panels(prior),strict=True):
                        self.assertEqual(actual["first"],prev["first"])
                        self.assertEqual(actual["steps"],prev["steps"])
                        self.assertEqual(sum(actual["waves"]),actual["batches"])
                        self.assertEqual(actual["secured"],actual["first"]-actual["abstain"])
                        self.assertEqual(actual["secured"],actual["refined"]-actual["remaining"]+
                                         actual["exact"])
                        self.assertGreaterEqual(actual["secured"],actual["floor"])
                        self.assertLessEqual(actual["debit"],q*actual["steps"])
                        self.assertLessEqual(actual["peak_per_row"],q)
                    for kind in ("ties","repeated"):
                        trial = new["stress"][kind]
                        base = reserve(BATCH,0)[0]
                        n = guarantee(base,q*BATCH,BATCH)
                        self.assertEqual(trial["secured"],n)
                        self.assertEqual(trial["exact"],n)
                        self.assertLessEqual(n,(q*BATCH-base)//280)
