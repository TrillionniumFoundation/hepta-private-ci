import json
import os
import unittest
import prefix_fit as fit
import prefix_replay as r


class PrefixReplay(unittest.TestCase):
    def test_receipts(self):
        raw = json.loads((r.HERE/"prefix_streams.json").read_bytes())
        report = json.loads((r.HERE/"prefix_score.json").read_bytes())
        for k,t in raw["blocks"].items():
            trials = [dict(zip(raw["modes"],seq,strict=True)) for seq in t["steps"]]
            self.assertEqual(len(trials),40)
            self.assertEqual(json.loads(json.dumps(r.summarize(trials),default=str)),report[k])
            for trial in trials:
                for mode,row in trial.items():
                    s = dict(zip(raw["fields"],row))
                    self.assertTrue(s["win"]<=s["retries"]<=s["n"] and 4*s["peak"]<=s["n"]+3)
                    self.assertLessEqual(s["retries"]+s["denials"],s["n"])
                    self.assertEqual(s["n"],trial["learn"][0])
                    D = r.MODES[mode][0]
                    if D is not None:
                        self.assertGreaterEqual(s["Bmin"],s["Pmin"])
                        self.assertGreaterEqual(s["Pmin"],-D)

    @unittest.skipUnless(os.getenv("MATRIX"),"public matrix")
    def test_frozen(self):
        self.assertEqual(fit.run(os.environ["MATRIX"]),json.loads((r.HERE/"prefix_priors.json").read_bytes()))

    @unittest.skipUnless(os.getenv("MATRIX"),"public matrix")
    def test_streams(self):
        a,b = r.run(os.environ["MATRIX"])
        for name,data in (("score",a),("streams",b)):
            self.assertEqual(json.loads(json.dumps(data,default=str)),
                             json.loads((r.HERE/("prefix_"+name+".json")).read_bytes()))
