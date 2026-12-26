from hashlib import sha256
import unittest
from .report import HERE,MAIN,read


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.r = read("results.json")
        self.panels = self.r["panels"]

    def test_lock_and_trials(self):
        self.assertEqual(read("source.json"),self.r["source"])
        for name,digest in self.r["source"]["code"].items():
            self.assertEqual(sha256((HERE/name).read_bytes()).hexdigest(),digest,name)
        self.assertEqual((self.r["draws"],self.r["seed"],len(self.panels)),(20000,24123131,12))
        flags = []
        for p in self.panels.values():
            self.assertEqual(len(p["cases"]),12)
            main = p["cases"][MAIN]
            for k,v in (("last",p["previous"]),("hash",p["cases"]["hash_task_parent"]["shared"]),
                        ("local",main["local"])):
                t = p["compared"][k]
                self.assertAlmostEqual(main["shared"]["brier"]-v["brier"],t["delta"],places=13)
                flags.append(t["interval"][1]<0)
        self.assertEqual(self.r["success"],all(flags))
        self.assertFalse(self.r["success"])

    def test_capacity_and_risk(self):
        for p in self.panels.values():
            for c in p["cases"].values():
                f = c["fit"]
                self.assertEqual(f["ledger"],dict(ack=147,returned=196,upload=196))
                self.assertEqual(len(f["support"]),8)
                self.assertEqual(c["query"][2:],[0,0])
                for counts in f["support"]:
                    self.assertTrue(0<sum(counts)<=128)
                    self.assertEqual(sum(counts[4:]),0)
                proof = c["certificate"]
                self.assertLessEqual(abs(proof["delta"]),proof["bound"])
                self.assertAlmostEqual(proof["actual"],c["shared"]["brier"],places=13)
                self.assertAlmostEqual(proof["actual"]-proof["exact"],proof["delta"],places=13)

    def test_clocks(self):
        for name in ("timing.json","timing_repeat.json"):
            panels = read(name)["panels"]
            self.assertEqual(panels.keys(),self.panels.keys())
            for key,p in panels.items():
                self.assertEqual(p["cases"].keys(),self.panels[key]["cases"].keys())
                for c in p["cases"].values():
                    self.assertEqual(set(c["fits"]),{"hia","c","python"})
                    for wall,cpu,count,audit,acpu in c["fits"].values():
                        self.assertTrue(wall>=count>0 and min(cpu,audit,acpu)>0)
