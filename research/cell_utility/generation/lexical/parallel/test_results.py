import json
from pathlib import Path
import unittest


class Results(unittest.TestCase):
    def test_identity_and_limits(self):
        root = Path(__file__).resolve().parent
        data = json.loads((root/"results.json").read_text())
        known = json.loads((root/"lock.json").read_text())
        for part in ("serial","fit"):
            proxy = known[part]["proxy"]
            self.assertEqual(sum(proxy["length_histogram"]),proxy["reads"])
            self.assertEqual(proxy["slot_support"],
                             [sum(proxy["length_histogram"][j:]) for j in range(6)])
        for item in data["panels"].values():
            pop = item["population"]
            self.assertEqual(pop["official"]+pop["mismatched"],pop["method_count"])
            self.assertEqual(pop["out_of_schema"],pop["unsupported_parallel"]+pop["unsupported_single"])
            self.assertEqual(item["upper"]["legal"]["steps"],pop["steps"]-pop["outside_policy"])
            for name,m in item["metrics"].items():
                self.assertEqual(m["slots"][1]["offered"],m["proposed_parallel"])
                self.assertEqual(m["slots"][1]["support"],pop["parallel"])
                if name=="base":
                    continue
                self.assertEqual(m["steps"]-item["metrics"]["single"]["steps"],
                                 m["parallel"]-m["harmful_extension"])
                key = {"reuse":"reuse_given_first","repeat":"repeat_given_first",
                       "shape":"repeat_given_first","twice":"repeat_given_first"}.get(
                           name,"legal_given_first")
                for field in ("steps","parallel","trials","tasks"):
                    self.assertLessEqual(m[field],item["upper"][key][field])
        self.assertEqual(len(data["tests"]),8)
        self.assertEqual(data["passed"],all(z["passed"] for z in data["tests"] if z["primary"]))
        for row in data["tests"]:
            m = data["panels"][row["source"]]["metrics"]
            k = "macro" if row["scope"]=="all" else "parallel_macro"
            self.assertAlmostEqual(m[row["model"]][k]-m[row["reference"]][k],row["improvement"])
            self.assertEqual(row["wins"]+row["ties"]+row["losses"],row["tasks"])
            self.assertEqual(row["passed"],row["interval"][0]>row["margin"])


if __name__=="__main__":
    unittest.main()
