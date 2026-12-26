import json
from hashlib import sha256
from pathlib import Path
from unittest import TestCase

from .topology import Scheme,combine

HERE = Path(__file__).parent


class Reconcile(TestCase):
    def test_pipes(self):
        data = (HERE/"results.json").read_bytes()
        r = json.loads(data)
        live = json.loads((HERE/"live.json").read_bytes())
        self.assertEqual(sha256(data).hexdigest(),live["record"])
        self.assertEqual(live["workers"],48)
        self.assertEqual(live["adoptions"],0)
        self.assertTrue(live["host_control_excluded"])
        self.assertEqual(r["network"]["four"],Scheme("four").metrics())
        self.assertEqual(len(live["batches"]),7)
        for key,w in live["results"].items():
            stats = r["panels"][key]
            self.assertEqual(stats["conditional_pass"],w["physical_plan_checks"])
            self.assertTrue(all(stats["checks"].values()))
            a = stats["cases"]["short24"]["four"]
            self.assertEqual(a,combine([d[key] for d in r["ledgers"]]))
            self.assertEqual((w["accepted"],w["used"],w["blank"]),(32256,1302,1302*9))
            self.assertEqual(w["payload"],a["total"])
            self.assertLess(w["payload"],stats["cases"]["full"]["complete"]["total"])
            self.assertLessEqual(a["busiest"]*2,stats["cases"]["short24"]["star"]["busiest"])
            self.assertEqual(w["frames"],sum(a["hops"].values()))
            self.assertEqual(w["pipe_bytes_with_prefix"],a["total"]+4*(w["frames"]+9*1302))
            self.assertEqual(w["logical_limit_met"],key!="diffuse")
            self.assertEqual(w["directions"],stats["logical_layout"])
            for field in ("requests","directions","blank","accepted","used"):
                self.assertEqual(w[field],sum(d[key][field] for d in live["batches"]))
            for z,d in zip(live["batches"],r["ledgers"],strict=True):
                self.assertEqual(z[key]["frames"],d[key]["hops"])
                self.assertEqual(z[key]["bytes"],d[key]["bytes"])
                self.assertEqual(z[key]["accepted"],4608)
            self.assertEqual(w["requests"],stats["cases"]["short24"]["complete"]["hops"]["query"])

    def test_timing(self):
        for name in ("live_time","live_time_repeat"):
            times = json.loads((HERE/(name+".json")).read_bytes())
            self.assertEqual(len(times["batches"]),7)
            spent = times["startup"]
            for row in times["batches"]:
                self.assertEqual(set(row),{"steady","switch","diffuse"})
                for measure in row.values():
                    self.assertGreater(min(measure.values()),0)
                    spent += measure["wall_ns"]
            self.assertLess(spent,times["wall"])
