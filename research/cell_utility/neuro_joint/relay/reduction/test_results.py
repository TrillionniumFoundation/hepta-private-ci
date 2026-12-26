import json
from unittest import TestCase


from ..fit import EPOCHS
from .fit import HERE,signatures
from .scoring import BITS,REFERENCES,gates,summarize


class Record(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f = json.loads((HERE/"frozen.json").read_text())
        cls.r = json.loads((HERE/"results.json").read_text())

    def test_prior(self):
        old = json.loads((HERE.parent/"results.json").read_text())
        self.assertEqual(self.f["program"],signatures())
        self.assertEqual(self.f["previous"],old["fitted"])
        self.assertEqual(self.f["stamp"],self.r["stamp"])
        for name in REFERENCES:
            self.assertEqual(self.r["aggregate"][name],old["aggregate"][name])

    def test_prices(self):
        steps = self.f["inputs"]["parts"]["B"]["steps"]*EPOCHS
        test = self.r["corpus"]["steps"]
        for key,history in self.f["fits"].items():
            self.assertEqual(history["sent"],steps*140)
            self.assertEqual(history["reply"],steps*140)
            meta = self.r["seeds"][key]["diagnostics"]
            for k in ("tree","star","refit"):
                self.assertEqual(meta[k]["payload"],test*140)
            for n in BITS:
                wire = meta[f"q{n}"]
                self.assertEqual(wire["payload"],test*7*((5*n+7)//8))
                self.assertLessEqual(wire["clipped"],wire["coordinates"])
                self.assertLessEqual(wire["vs_fp64"]["mean"],wire["mean_radius"]+1e-12)
                self.assertLessEqual(wire["vs_fp64"]["maximum"],wire["max_radius"]+1e-12)

    def test_paired_scores(self):
        report = self.r
        summary = summarize(report["seeds"])
        self.assertEqual(report["aggregate"],summary)
        for name,bases in report["paired"].items():
            for base,values in bases.items():
                for metric in ("brier","hit"):
                    self.assertAlmostEqual(values[metric][0],summary[name][metric]-summary[base][metric])
        self.assertEqual(report["gates"],gates(self.f,report["seeds"],report["paired"],
                                             report["corpus"]["steps"]))
