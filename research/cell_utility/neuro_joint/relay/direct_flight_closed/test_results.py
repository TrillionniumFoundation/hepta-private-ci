import unittest
from .report import read
from .run import lock, digest
from .formula import ORDERS, METRICS
from .experiment import summarize


class PublishedClosed(unittest.TestCase):
    def test_paired(self):
        result, old = read("results"), read("../direct_flight_offer/results")
        self.assertEqual(result["source"], lock())
        self.assertEqual(result["baseline"], digest(old))
        self.assertEqual(result["pairs_verified"], 6305)
        self.assertEqual(result["abi_verified"], dict(per_backend=6305, bad_pairs=59236, bad_shapes=6))
        for name in ("original", "exchanged"):
            x = result[name]
            self.assertEqual(x["physical"], old[name]["physical"])
            panels = x["observed"]["panels"]
            self.assertEqual(x["observed"]["fields"], list(METRICS))
            self.assertEqual(x["original"], summarize(panels[:1]))
            self.assertEqual(x["reordered"], summarize(panels[1:]))
            self.assertEqual(len(panels), 17)
            for p, prior in zip(panels, old[name]["observed"]["panels"], strict=True):
                self.assertEqual(p["full"], [*prior["values"][-1][:3], prior["values"][-1][-1]])
                self.assertEqual([sum(z) for z in zip(*p["shares"], strict=True)],
                                 [n*ORDERS for n in p["full"][:3]])
                for (g, u, d), v in zip(p["shares"], prior["shares"], strict=True):
                    self.assertEqual([g, u+d, 9000*g-u-d], v[:3])
                a, b, c, d, e, f, h, i, j, k = p["stats"]
                self.assertTrue(a <= b <= c and e <= d and f <= a and i <= h <= f*256)
                self.assertEqual((j+p["full"][1]) % 6, 0)
                self.assertEqual((k+p["full"][2]) % 6, 0)

    def test_clocks(self):
        for i, path in enumerate(("time", "time_repeat")):
            x = read(path)
            self.assertEqual(x["reverse"], i)
            warm = x["warm"]
            self.assertEqual(warm["count"], 6305)
            for measurements in warm["samples"].values():
                self.assertEqual(len(measurements), 9)
            for name in ("original", "exchanged"):
                for key in ("python", "hia", "c", "subsets", "independent_reconstruction", "preparation"):
                    self.assertEqual(len(x[name][key]), 17)
