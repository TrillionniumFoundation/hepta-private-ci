from fractions import Fraction as F
from hashlib import sha256
import json
from unittest import TestCase

from . import live as l


class Audit(TestCase):
    def test_constraints_and_bills(self):
        out = json.loads((l.HERE/"results.json").read_bytes())
        for name,digest in out["files"].items():
            self.assertEqual(sha256((l.HERE/name).read_bytes()).hexdigest(),digest)
        self.assertEqual(out["passed"],out["results"]["original"]["law"]["strict"])
        for name,result in out["results"].items():
            law,history = result["law"],result["training"]
            self.assertEqual(history["checkpoints"],64)
            self.assertTrue(history["same_updates"])
            optimal = law["optimum"]
            self.assertEqual(F(optimal["binary"]["net"])+F(law["label_gain"]),F(optimal["label"]["net"]))
            self.assertGreaterEqual(F(law["label_gain"]),0)
            self.assertGreaterEqual(F(law["training_cost"]),0)
            for record in (law["original"],law["strong"],law["unconstrained"],
                           *law["frozen"].values(),*optimal.values()):
                self.assertEqual(F(record["net"]),F(record["correct"])-F(record["reads"])/50-
                                 (F(record["query"])+F(record["items"]))/100)
            for mode,record in history["totals"].items():
                r = record["totals"]
                self.assertEqual(r["n"],32768)
                self.assertEqual(r["points"],100*r["correct"]-2*r["reads"]-r["bits"])
                self.assertEqual(len(history["streams"][mode]),16)
                for key,value in r.items():
                    self.assertEqual(value,sum(v[key] for v in history["streams"][mode].values()))
                loss,gain = F(record["loss"]),F(record["gain"])
                self.assertEqual(F(record["mean_savings"])+loss,F(history["totals"]["previous"]["loss"]))
                for h,delta in record["cumulative"].items():
                    self.assertEqual(F(delta),int(h)*gain-loss)
                time = record["payback"]
                if time is None:
                    self.assertLessEqual(gain,0)
                    self.assertGreaterEqual(loss,0)
                elif time:
                    self.assertLessEqual((time-1)*gain,loss)
                    self.assertGreater(time*gain,loss)
                else:
                    self.assertLess(loss,0)
