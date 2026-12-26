from fractions import Fraction
from hashlib import sha256
import json
from unittest import TestCase

from . import live as l


class Report(TestCase):
    def test_baseline_equivalence(self):
        lock,report = [json.loads((l.f.HERE/path).read_bytes()) for path in ("lock.json","results.json")]
        old = json.loads((l.f.t.HERE/"results.json").read_bytes())
        for item in (lock,report):
            for name,want in item["files"].items():
                self.assertEqual(want,sha256((l.f.HERE/name).read_bytes()).hexdigest())
        self.assertEqual(report["cut"],old["cut"])
        self.assertEqual(report["old_tool_calls"],old["tool_calls"])
        self.assertTrue(report["old_verified"] and report["unchanged"])
        self.assertEqual(set(l.PRIMARY),set(report["paired"]))
        total = 0
        for budget,table in report["results"].items():
            self.assertEqual(set(table),set(l.ARMS))
            ref = table["fixed"]["raw"]
            for key in l.v.FIELDS:
                self.assertEqual(ref[key],old["results"][budget]["mention_first"]["raw"][key])
            for arm,values in table.items():
                data = values["raw"]
                self.assertEqual(data["correct"],ref["correct"]+data["added"]-data["lost"])
                self.assertEqual(data["reads"],ref["reads"]+data["extra_reads"]-data["saved_reads"])
                self.assertEqual(data["trials"],396)
                self.assertEqual(data["refused"],34)
                self.assertLessEqual(data["affected"],data["changed_calls"])
                self.assertLessEqual(data["added"]+data["lost"],data["affected"])
                self.assertAlmostEqual(values["net"],values["correct"]-.02*values["reads"])
                total += data["reads"]
            self.assertEqual(table["choose"]["raw"]["reads"],ref["reads"])
            fit = lock["details"][budget]
            for name in ("choose","stop","plain","fixed"):
                self.assertGreaterEqual(Fraction(fit[name]["penalized"]),Fraction(fit["fixed"]["utility"]))
        self.assertEqual(total,report["tool_calls"])
        self.assertEqual(report["all_pass"],all(v["ci"][0]>0 for v in report["paired"].values()))
        for name,pair in report["paired"].items():
            ref = (report if name in l.ARMS else old)["results"]["3"][name]["net"]
            self.assertAlmostEqual(pair["diff"],report["results"]["3"][l.f.MAIN]["net"]-ref)
