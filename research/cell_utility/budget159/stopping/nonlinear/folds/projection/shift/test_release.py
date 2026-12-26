import json
from hashlib import sha256
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent


class Release(unittest.TestCase):
    def test_bindings(self):
        a = json.loads((HERE/"shifts.json").read_bytes())
        r = json.loads((HERE/"shifts_eval.json").read_bytes())
        for name,pin in a["inputs"].items():
            self.assertEqual(sha256((HERE/name).read_bytes()).hexdigest(),pin)
        self.assertEqual(sha256((HERE/"shifts.json").read_bytes()).hexdigest(),r["selection"])
        self.assertEqual(sha256((HERE.parent/"projection_eval.json").read_bytes()).hexdigest(),r["baseline"])

    def test_recovery(self):
        settings = json.loads((HERE/"shifts.json").read_bytes())
        results = json.loads((HERE/"shifts_eval.json").read_bytes())
        reference = json.loads((HERE.parent/"projection_eval.json").read_bytes())
        for dom in ("airline","retail"):
            self.assertLess(settings[dom]["separator"]["other_max"],.65)
            for k,fold in enumerate(results[dom]):
                self.assertEqual(fold["nonpositive"],0)
                for arm,report in fold["arms"].items():
                    expected = reference[dom]["folds"][k]
                    learned = settings[dom]["folds"][k][arm]
                    self.assertEqual(learned["scale"]["nonpositive"],0)
                    self.assertEqual(learned["ungated"][0]["changed"],0)
                    self.assertGreater(learned["ungated"][1]["changed"],1)
                    self.assertLess(report["full_replay_error"],1e-9)
                    for name in ("static","dynamic","float32"):
                        x = report[name]
                        self.assertEqual(x["inside"],x["rows"])
                        self.assertEqual(x["recovered"],expected["actions"])
                        self.assertEqual(x["reordered"],0)
                        self.assertGreater(x["minimum"],0)
                        self.assertEqual(x["correct"],expected["methods"][arm]["actions"])
                        self.assertEqual(x["exact"],expected["methods"][arm]["exact"])
