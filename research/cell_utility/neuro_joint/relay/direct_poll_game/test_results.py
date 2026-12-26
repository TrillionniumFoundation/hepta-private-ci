import unittest
from .run import root,lock,DOMAINS,MODES
from .report import read


class Check(unittest.TestCase):
    def test_links(self):
        s = read("decisions.json")
        r = read("results.json")
        self.assertEqual(s["source"],lock())
        self.assertEqual(r["source"],lock())
        self.assertEqual(r["prior"],root(s))
        for d in DOMAINS:
            for tag,configs in s["panels"][d].items():
                self.assertEqual(len({v["actions"] for v in configs.values()}),1)
                self.assertEqual(set(configs),set(MODES))

    def test_costs(self):
        for d,rows in read("results.json")["panels"].items():
            self.assertEqual(len(rows),10)
            for tag,configs in rows.items():
                for v in configs.values():
                    self.assertGreaterEqual(v["sum_local_bytes"],v["measured_bytes"])
                    self.assertGreaterEqual(v["sum_local_polls"],v["polls"])
                    self.assertEqual(v["wire"],v["measured_bytes"]+33+v["drain"])
                    self.assertGreaterEqual(min(v["extra_bytes"],v["extra_polls"]),0)


if __name__=="__main__":
    unittest.main()
