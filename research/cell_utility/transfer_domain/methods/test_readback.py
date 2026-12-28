import json
import unittest

from .model import HERE,root


class Evaluation(unittest.TestCase):
    def test_groups(self):
        f = json.loads((HERE/"frozen.json").read_bytes())
        r = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(r["training"],root(f))
        self.assertEqual((r["dialogues"],r["decisions"],r["calls"]),(2482,24363,7666))
        self.assertEqual(r["active"],f["catalogues"][1])
        for k,v in r["methods"].items():
            if "errors" not in v:
                continue
            counts = v["groups"]
            for field in ("ranked","ties","final","n"):
                self.assertEqual(sum(counts[g][field] for g in ("known","other_service","new_method")),
                                 counts["calls"][field])
            self.assertAlmostEqual(1-sum(v["errors"].values())/r["decisions"],v["step_hit"])
            self.assertLessEqual(v["hit"],r["methods"]["oracle"]["hit"])
        self.assertGreater(r["methods"]["projected"]["hit"],r["methods"]["combined"]["hit"])
        self.assertTrue(r["passed"])
        self.assertEqual(r["overlap"]["train"]+r["overlap"]["test"],0)
