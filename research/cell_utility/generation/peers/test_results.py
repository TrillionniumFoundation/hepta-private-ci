import json
import unittest
from ..data import HERE


class OnlineResults(unittest.TestCase):
    def test_mass(self):
        data = json.loads((HERE/"peers/clusters.json").read_bytes())["profile"]
        self.assertEqual(sum(data["sizes"]),16142)
        self.assertEqual(data["global_transitions"],341269)
        for bank in data["counts"]:
            self.assertEqual(sum(bank["targets"]),9885096)
            self.assertEqual(bank["sources"],[8]*8)
            self.assertEqual(bank["sparse_bytes"],12*(8+sum(bank["transitions"])))

    def test_comparisons(self):
        record = json.loads((HERE/"peers/results.json").read_bytes())
        self.assertEqual(len(record["measurements"]),2)
        for name,item in record["panels"].items():
            rates = item["metrics"]
            for key,t in item["tests"].items():
                self.assertAlmostEqual(t["gain"],rates[key]["macro"]-rates["primary"]["macro"])
                self.assertTrue(t["bounds"][0]>0)
            groups = item["groups"]
            self.assertEqual(sum(g["n"] for g in groups),item["dialogues"])
            self.assertAlmostEqual(sum(g["n"]*g["gain"] for g in groups)/item["dialogues"],
                                   item["tests"]["pooled"]["gain"])
            self.assertGreater(sum(g["lost"] for g in groups),item["dialogues"]*.4)
            for k,v in item["remote"].items():
                self.assertEqual(v["requests"],item["targets"]*int(k))
                self.assertEqual(v["bytes"],2066*v["requests"])
            for k in ("short","decoy","full"):
                guard = item[k]["guard"]
                self.assertLessEqual(guard["largest_regret_bits"],guard["bits_cap"]+1e-8)
            self.assertLess(rates["full"]["loss"],rates["primary"]["loss"])
            self.assertTrue(item["passed"])
