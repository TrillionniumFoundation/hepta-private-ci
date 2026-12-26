import unittest
from .run import root,lock,DOMAINS
from .report import read


class Exact(unittest.TestCase):
    def test_frozen(self):
        s = read("decisions.json")
        r = read("results.json")
        self.assertEqual(s["source"],lock())
        self.assertEqual(r["source"],lock())
        self.assertEqual(r["prior"],root(s))
        for d in DOMAINS:
            for name,result in r["outcomes"][d].items():
                self.assertEqual(result["causal"]["width"],s["roster"][d][name]["queried"])

    def test_limiting_cases(self):
        for d,rows in read("results.json")["outcomes"].items():
            for name,item in rows.items():
                cert = item["disclosed"]
                self.assertLessEqual(cert["lower"],cert["upper"])
                self.assertLessEqual(cert["upper"],item["returned"])
                self.assertLessEqual(cert["lower"],min(item["causal"].values()))
                self.assertLessEqual(item["previous_lower"],cert["upper"])
                if d=="retail" or name.endswith("/None"):
                    self.assertEqual(cert["upper"],0)
                if item["direct"] and item["direct"]["minimum"] is not None:
                    q = item["direct"]["minimum"]
                    self.assertLessEqual(cert["lower"],q)
                    self.assertLessEqual(q,cert["upper"])


if __name__=="__main__":
    unittest.main()
