import json
import unittest
from talk_data import HERE


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


class Machines(unittest.TestCase):
    def test_direct(self):
        mac = read("talk_peer_arm")["hub"]
        local = read("talk_hub")
        self.assertEqual(mac["exact"],local["exact"])
        self.assertEqual(mac["full"],local["full"])
        self.assertEqual(mac["rows"].keys(),local["rows"].keys())
        for k,w in mac["rows"].items():
            other = local["rows"][k]
            self.assertLess(abs(w["residual"]-other["residual"]),1e-12)
            self.assertEqual({a:b for a,b in w.items() if a!="residual"},
                             {a:b for a,b in other.items() if a!="residual"})

    def test_iterates(self):
        mac = read("talk_peer_arm")["pcg"]
        local = read("talk_circuit")
        self.assertEqual(mac["cost"],local["cost"])
        self.assertEqual(mac["exact"],local["exact"])
        diffs = []
        for method,series in mac["solvers"].items():
            for step,v in series.items():
                prev = local["solvers"][method][step]
                for key in ("exact","cover"):
                    self.assertEqual(v[key],prev[key])
                if prev["digest"]!=v["digest"]:
                    diffs.append((method,step))
                for d in v["decisions"]:
                    self.assertFalse(d["false"])
        self.assertEqual(sorted(diffs),[("diagonal","32"),("none","32")])

    def test_check(self):
        for filename in ("talk_peer_arm","talk_peer_local"):
            receipt = read(filename)
            self.assertEqual(receipt["check"]["checked"],42)
            self.assertLess(receipt["check"]["relative_gap"],1e-10)
            self.assertLess(receipt["check"]["max_residual_change"],1e-10)
            self.assertEqual(any(receipt["warnings"].values()),filename=="talk_peer_arm")
