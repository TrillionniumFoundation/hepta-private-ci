import unittest
from .report import read
from .run import lock, digest
from .verify import METHODS
from .bounds import sign
from .experiment import summarize


class PublishedPartial(unittest.TestCase):
    def test_paired(self):
        result, old = read("results"), read("../direct_flight_offer/results")
        base = read("../direct_flight_evidence/results")
        self.assertEqual(result["source"], lock())
        self.assertEqual(result["baseline"], digest(old))
        self.assertEqual(result["observer"], digest(base))
        for name in ("original","exchanged"):
            x = result[name]
            self.assertEqual(x["physical"], old[name]["physical"])
            panels = x["observed"]["panels"]
            self.assertEqual(x["original"], summarize(panels[:1]))
            self.assertEqual(x["reordered"], summarize(panels[1:]))
            self.assertEqual(len(panels), 17)
            for p, prior, evidence in zip(panels, old[name]["observed"]["panels"],
                                          base[name]["observed"]["panels"], strict=True):
                self.assertEqual(p["basic"], evidence["costs"][0])
                self.assertEqual(p["full"], evidence["costs"][2])
                for m in METHODS:
                    info = p["methods"][m]
                    states, peers = info["stages"], info["order"]
                    self.assertEqual(len(states), len(peers)+1)
                    pending = list(range(1, 8))
                    self.assertEqual(states[0]["charge"], 0)
                    for i, state in enumerate(states):
                        for j, row in enumerate(prior["shares"]):
                            for col, key in enumerate(("gross", "wire", "net")):
                                a, b = state[key][j]
                                self.assertTrue(a <= row[col] <= b)
                            self.assertEqual(state["signs"][j], sign(state["net"][j]))
                        if i < len(peers):
                            self.assertIn("unresolved", state["signs"])
                            pending.sort(key=lambda j: (m == "unresolved" and state["signs"][j] != "unresolved", j))
                            self.assertEqual(peers[i], pending.pop(0))
                            added = states[i+1]["charge"]-state["charge"]
                            self.assertGreaterEqual(added, 6)
                            self.assertEqual((added-6) % 8, 0)
                    self.assertEqual(states[-1]["signs"], p["signs"])
                    self.assertNotIn("unresolved", p["signs"])
                    self.assertGreaterEqual(p["full"]-states[-1]["charge"], 6*len(pending))
