import unittest
from .run import lock,root,load,DOMAINS
from .report import read


class Wire(unittest.TestCase):
    def setUp(self):
        self.r = read("results.json")

    def test_sources(self):
        self.assertEqual(self.r["source"],lock())
        self.assertEqual(self.r["prior"],root(load("../direct_bit_cover/decisions.json")))
        for d in DOMAINS:
            self.assertEqual(len(self.r["panels"][d]),42)

    def test_trace(self):
        for d,table in self.r["panels"].items():
            for key,row in table.items():
                self.assertEqual(row["application"]+row["control"],sum(row["bytes"].values()))
                self.assertEqual(row["forward"]+row["backward"],sum(row["bytes"].values()))
                if key.endswith("/ready"):
                    known = table[key.removesuffix("ready")+"known"]
                    self.assertEqual(row["questions"],known["questions"])
                    self.assertEqual(row["application"]-known["application"],row["bytes"].get("in_ready",0))
                if not key.startswith("global/None/counter"):
                    ref = table[key.rsplit("/",1)[0]+"/push"]
                    self.assertEqual(ref["actions"],row["actions"])
        for file in ("clock.json","clock_repeat.json"):
            for d,t in read(file).items():
                self.assertEqual(set(t["runs"]),set(self.r["panels"][d]))
                for clock in t["runs"].values():
                    for field in ("wall","dispatcher"):
                        r = clock[field]
                        self.assertEqual(r["total_ns"],r["start_ns"]+r["replay_ns"]+r["end_ns"])
                        self.assertGreater(r["total_ns"],0)


if __name__=="__main__":
    unittest.main()
