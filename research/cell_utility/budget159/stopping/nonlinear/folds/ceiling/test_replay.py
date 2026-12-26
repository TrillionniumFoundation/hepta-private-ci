from hashlib import sha256
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent


class CoverageTests(unittest.TestCase):
    def test_bounds(self):
        value = json.loads((HERE/"ceilings.json").read_bytes())
        for name,digest in value["code"].items():
            self.assertEqual(sha256((HERE/name).read_bytes()).hexdigest(),digest)
        self.assertEqual(sha256((HERE.parent/"folds_eval.json").read_bytes()).hexdigest(),value["reference"])
        for domain,expected in (("airline",[200,278,313,347]),("retail",[381,561,610,997])):
            totals = [0]*4
            self.assertEqual(len(value[domain]),5)
            for panel in value[domain]:
                previous = 0
                for j,key in enumerate(("current","previous","position","history")):
                    row = panel[key]
                    self.assertTrue(row["majority"]<=row["lower"]==row["upper"]<=row["trials"]-row["internal"])
                    self.assertGreaterEqual(row["lower"],previous)
                    totals[j] += row["lower"]
                    previous = row["lower"]
                self.assertEqual(previous,panel["history"]["trie"])
            self.assertEqual(totals,expected)
