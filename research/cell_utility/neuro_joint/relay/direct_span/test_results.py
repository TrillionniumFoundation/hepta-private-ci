import json
from unittest import TestCase

from prefix import DOMAINS
from ..teacher_transfer.streams import ARMS,TEACHERS
from .basis import PRIMARY
from .lock import HERE
from .scoring import old_records,prior_table,reports
from .wire import configurations,cost


def read(name):
    return json.loads((HERE/(name+".json")).read_text())


class Audit(TestCase):
    def test_training(self):
        frozen = read("frozen")
        costs = read("../direct_rows/results")["panels"]
        self.assertEqual(frozen["source"],read("source"))
        self.assertEqual(len(frozen["panels"]),24)
        for key,p in frozen["panels"].items():
            self.assertEqual(p["tight"],costs[key]["cap"])
            self.assertEqual(p["old"],costs[key]["total"]["bitmap"])
            widths,methods = configurations(p["tight"],p["old"])
            self.assertEqual(widths,p["widths"])
            self.assertEqual(set(p["variants"]),set(methods))
            for tag,v in p["variants"].items():
                d = methods[tag][1]
                self.assertEqual(v["d"],d)
                self.assertEqual(v["under_tight"],cost(d)<=p["tight"])
                self.assertEqual(v["under_old"],cost(d)<=p["old"])
                self.assertEqual(v["failed"],cost(d)>p["old"])
                if v["failed"]:
                    continue
                self.assertIn(v["rank"],(d,d+1))
                self.assertEqual(v["spent"],6125+7*(d*d+15*d))
                self.assertEqual(v["spent"],sum(v["costs"].values()))
                self.assertEqual(v["accepted"],v["upper_delta"]<0)
                self.assertLessEqual(v["actual_delta"],v["upper_delta"])
                self.assertAlmostEqual(v["proposed_gap"],v["anchor_gap"]+v["actual_delta"],places=7)
                self.assertAlmostEqual(v["proposed_gap"],
                                       v["subspace_gap"]+v["transport_gap"]+v["rounding_gap"],places=7)
                self.assertEqual(v["gap"],v["proposed_gap" if v["accepted"] else "anchor_gap"])
                self.assertEqual(v["basis_bytes"],8*321*(d+1)*8)

    def test_tables(self):
        result,frozen = read("results"),read("frozen")
        self.assertEqual(result["primary"],PRIMARY)
        self.assertEqual(result["stamp"],frozen["stamp"])
        keys = [f"{d}_{t}_{a}" for d in DOMAINS for t in TEACHERS for a in ARMS]
        training = frozen["panels"]
        panels = {k:result["panels"][k] for k in keys}
        self.assertEqual(reports(panels,training),result["all_arms"])
        self.assertEqual(reports({k:v for k,v in panels.items() if k.endswith("_pair")},training),
                         result["mixtures"])
        rebuilt = prior_table(panels,training,old_records(),read("../direct_rows/results")["panels"])
        self.assertEqual(rebuilt,result["prior"])
        self.assertEqual(len(rebuilt),31)

    def test_timing(self):
        clock = read("timing")["fit"]["panels"]
        frozen = read("frozen")["panels"]
        for k,m in clock.items():
            for tag in frozen[k]["variants"]:
                v = m[tag]
                if v:
                    self.assertEqual(v["total"],sum(s for n,s in v.items() if n not in ("total","audit")))
