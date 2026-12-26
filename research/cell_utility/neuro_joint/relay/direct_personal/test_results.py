from hashlib import sha256
import json
from unittest import TestCase

from ..direct_shards.wire import N
from ..transport.frames import HEADER
from .lock import HERE
from .report import costs,summary,times
from .run import CONTROLS,EDIT,VARIANTS


def load(name):
    return json.loads((HERE/name).read_text())


class Results(TestCase):
    def test_account(self):
        data = load("results.json")
        baseline = load("../direct_stream/frozen.json")
        self.assertEqual(data["source"],load("source.json"))
        for key,h in data["source"]["code"].items():
            self.assertEqual(h,sha256((HERE/key).read_bytes()).hexdigest())
        self.assertEqual(set(data["panels"]),set(baseline["panels"]))
        for key,p in data["panels"].items():
            ref = baseline["panels"][key]
            trained = False
            for i,(v,old) in enumerate(zip(p["waves"],ref["waves"],strict=True)):
                traffic = v["traffic"]
                self.assertEqual(traffic["original"],old["bill"]["spent"])
                self.assertEqual(traffic["shadows"],8*traffic["original"])
                self.assertEqual(traffic["rows"],old["bill"]["credit"])
                self.assertEqual(traffic["local"],0)
                self.assertEqual(traffic["all_upload"],7*(HEADER.size+8*N))
                self.assertEqual(traffic["other_upload"],traffic["all_upload"])
                self.assertEqual(v["no_prior_step"],not trained)
                if not trained:
                    self.assertEqual(v["scores"]["personal"],v["scores"]["local_half"])
                trained |= bool(old["accepted"])
                for name in CONTROLS:
                    self.assertEqual(v["scores"][name],old["scores"][name])
                if i==0:
                    self.assertTrue(all(m==v["scores"]["flat"] for m in v["scores"].values()))
                self.assertLessEqual(v["audit"]["difference"],1.e-9)
                self.assertLessEqual(v["audit"]["gradient"],1.e-8)
                self.assertLessEqual(v["audit"]["change"],1.e-9)
                self.assertLessEqual(v["audit"]["contraction"],1.e-9)
            for subset,parts in (("all",p["waves"]),("later",p["waves"][1:])):
                scores = p[subset]["scores"]
                self.assertEqual(set(scores),set(VARIANTS))
                for name in CONTROLS:
                    self.assertEqual(scores[name],ref[subset]["scores"][name])
                for arm,record in scores.items():
                    for metric,value in record.items():
                        total = sum(w["tasks"]*w["scores"][arm][metric] for w in parts)
                        self.assertAlmostEqual(value,total/p[subset]["tasks"],places=12)
        result = costs(data["panels"].values())
        self.assertEqual(result["no_prior"],18)
        self.assertEqual(result["traffic"]["original"],321600)
        self.assertEqual(result["traffic"]["rows"],356730)
        self.assertEqual((result["rows"],result["tasks"]),(13320,654))
        for subset in ("all","later"):
            for values in summary(data["panels"].values(),subset).values():
                self.assertEqual(values["wins"]+values["ties"]+values["losses"],12)

    def test_time(self):
        for path in ("timing.json","timing_repeat.json"):
            clock = load(path)
            self.assertEqual(set(clock["panels"]),set(load("results.json")["panels"]))
            for p in clock["panels"].values():
                self.assertEqual(len(p["waves"]),4)
                for w in p["waves"]:
                    self.assertEqual(set(w["edit_clocks"]),set(EDIT))
                    self.assertEqual(sum(t for k,t in w.items() if k not in ("total","edit_clocks")),
                                     w["total"])
                    self.assertLess(sum(sum(t.values()) for t in w["edit_clocks"].values()),
                                    w["edits_audit"])
            self.assertGreater(times(clock)["shadows"],0)
