import json
from unittest import TestCase

from prefix import DOMAINS
from .lock import HERE
from .scoring import gates
from .streams import ARMS,TEACHERS,donors


class Report(TestCase):
    def test_panel(self):
        lock = json.loads((HERE/"frozen.json").read_text())
        report = json.loads((HERE/"results.json").read_text())
        self.assertEqual(report["stamp"],lock["stamp"])
        self.assertEqual(report["gates"],gates(report["panels"]))
        self.assertEqual(len(report["panels"]),6)
        for domain in DOMAINS:
            for target in TEACHERS:
                key = domain+"_"+target
                panel = report["panels"][key]
                for field,v in lock["panels"][key].items():
                    self.assertEqual(panel[field],v)
                self.assertEqual(panel["donors"],list(donors(target)))
                self.assertEqual(panel["roster"],lock["inventory"][domain]["roster"])
                self.assertEqual(panel["roster"]["overlap"],0)
                m = panel["training"]
                self.assertEqual(m["rows"]%2,0)
                self.assertEqual(panel["projection_bytes_per_seed_arm"],35*m["rows"])
                calls = m["calls"]
                self.assertEqual(calls["first"]+calls["second"],calls["pair"]+calls["complement"])
                primary,meta = panel["primary"],panel["target"]
                self.assertEqual(primary["rows"],meta["rows"])
                self.assertEqual(primary["tasks"]+meta["empty_tasks"],panel["roster"]["test"])
                if panel["sensitivity"]=="identical":
                    self.assertEqual(meta["ignored_rows"],0)
                elif panel["sensitivity"]:
                    self.assertEqual(panel["sensitivity"]["rows"]+meta["ignored_rows"],meta["rows"])
                    self.assertEqual(panel["sensitivity"]["tasks"]+meta["ignored_tasks"],primary["tasks"])
                metrics = primary["metrics"]
                for arm,effect in primary["pair_minus_single"].items():
                    self.assertAlmostEqual(effect["delta"],metrics["pair"]["brier"]-metrics[arm]["brier"])
                    self.assertLessEqual(effect["wins"]+effect["ties"],primary["tasks"])
                for arm in ARMS:
                    baseline = metrics[arm+"_constant"]
                    p = calls[arm]/m["rows"]
                    rate = primary["call_rate"]
                    self.assertAlmostEqual(baseline["brier"],rate*(1-p)**2+(1-rate)*p*p)
                    self.assertAlmostEqual(baseline["mean_probability"],p)
                    self.assertAlmostEqual(baseline["hit"],rate if p>.5 else 1-rate)
                for values in metrics.values():
                    for k in ("brier","hit","predicted_calls","mean_probability"):
                        self.assertTrue(0.<=values[k]<=1.)
                    self.assertEqual(sum(u["rows"] for u in values["conditional"].values() if u),meta["rows"])
