import unittest
from .report import read
from .run import lock, digest
from .experiment import summarize
from .codec import MODES
from .transfer import METHODS


class PublishedReports(unittest.TestCase):
    def test_charges(self):
        result = read("results")
        old = read("../direct_flight_stop/results")
        self.assertEqual(result["source"], lock())
        self.assertEqual(result["stopping"], digest(old))
        for name in ("original", "exchanged"):
            x = result[name]
            self.assertEqual(x["physical"], old[name]["physical"])
            panels = x["observed"]["panels"]
            self.assertEqual(x["original"], summarize(panels[:1]))
            self.assertEqual(x["reordered"], summarize(panels[1:]))
            self.assertEqual(len(panels), 17)
            for p, raw in zip(panels, old[name]["observed"]["panels"], strict=True):
                b, h, m, d = p["counts"]
                self.assertEqual(d, max(m-1, 0).bit_length())
                self.assertEqual(p["before"], raw["before"])
                lengths = p["lengths"]
                self.assertEqual(lengths["legacy"][:4], [42+8*b, 42+8*h, 84+8*(b+h), 56+8*(b+h)])
                self.assertEqual(p["depth"], [1+len(raw["methods"][key]["order"]) for key in METHODS])
                for j, k in enumerate(METHODS):
                    cost = raw["basic"]+raw["methods"][k]["stages"][-1]["charge"]
                    self.assertEqual(lengths["legacy"][4+j], cost)
                for k in MODES[1:]:
                    basic, hidden, split, combined, first, second = lengths[k]
                    self.assertEqual(basic+hidden, split)
                    self.assertLessEqual(combined, 7*7+7*b+6*h)
                    self.assertLessEqual(split, 7*12+7*b+6*h)
                    self.assertLessEqual(max(first, second), split)
                for u, v in zip(MODES[1:], MODES[2:]):
                    for a, z in zip(lengths[u], lengths[v], strict=True):
                        self.assertLessEqual(z, a)
