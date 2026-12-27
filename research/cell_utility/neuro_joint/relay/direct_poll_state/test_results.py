from .report import read,root,HERE,json,summary,F
from .machine import automaton
import unittest


class Check(unittest.TestCase):
    def test_sizes(self):
        v,clocks = read()
        prior = json.loads((HERE/"../direct_poll_adapt/results.json").read_bytes())
        self.assertEqual(root(prior),v["prior"])
        for name,d in v["records"].items():
            n = int(name)
            _,r = automaton(n)
            for k in r:
                self.assertEqual(r[k],d[k])
            self.assertEqual(d["operations"],3*r["active"])
            self.assertEqual(d["transport"]["lost"]["partial"],2)
            self.assertIsNone(d["transport"]["lost"]["terminal"])
            self.assertEqual(d["transport"]["mismatch"]["terminal"],2)
            self.assertEqual(d["transport"]["complete"]["bytes"],6*n+3)
            p = d["prices"]
            self.assertEqual(F(p["net"])-F(p["full"]),5*(7*n+3))

    def test_time(self):
        v,clocks = read()
        for n in v["records"]:
            result = summary(v,clocks,n)
            for k in ("hia","c"):
                self.assertGreater(result[k]["cpu"],0)
                for clock in clocks:
                    arm = clock["cases"][n]
                    self.assertEqual(len(arm["driver"]["times"][k]),7)
                    self.assertEqual(len(arm["wire"][k]),7)
