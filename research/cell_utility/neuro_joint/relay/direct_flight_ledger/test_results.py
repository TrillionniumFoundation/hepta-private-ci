from unittest import TestCase
import json
from .run import HERE,FIXED,lock,digest
from .projection import project
from .report import summary


class Recorded(TestCase):
    def test_bills(self):
        data,prior = [json.loads((d/"results.json").read_bytes()) for d in (HERE,FIXED)]
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["fixed"],digest(prior))
        for role in ("original","exchanged"):
            self.assertEqual(data[role]["physical"],prior[role]["physical"])
            panels,fixed = [p[role]["observed"]["panels"] for p in (data,prior)]
            self.assertEqual(len(panels),17)
            for p,q in zip(panels,fixed,strict=True):
                self.assertEqual(set(p),{"local","matched"})
                for key in p:
                    ref = q["methods"][key]["records"]
                    study = project(ref)
                    for name,x in study.items():
                        self.assertEqual(x,p[key][name])
                    stats = p[key]["stats"]
                    self.assertEqual(stats.get("logical_controls",0),sum(r[0].bit_count() for r in ref))
                    self.assertTrue(0<=stats.get("hidden_complete",0)<=stats.get("complete",0))
                    self.assertTrue(0<=stats.get("hidden_reply",0)<=stats.get("reply",0))
                    self.assertLessEqual(stats.get("controls",0),stats.get("logical_controls",0))
                    self.assertLessEqual(stats.get("frames",0),stats.get("logical_frames",0))
                    if key=="local":
                        self.assertEqual(stats.get("reply",0),0)
            self.assertEqual(summary(panels,"local")["stats"]["seed"],
                             summary(panels,"matched")["stats"]["seed"])

    def test_corrected(self):
        from .test_groups import example
        from .correction import corrected
        for fee in (0,8,32):
            a = corrected(example(True),fee)
            b = corrected(example(False),fee)
            self.assertEqual(a,b)
            self.assertEqual(a[14],-84)
