import unittest
from .report import read
from .run import lock, digest
from .experiment import summarize
from .timing import HOST, NATIVE


class PublishedBatch(unittest.TestCase):
    def test_match(self):
        result = read("results")
        old = read("../direct_flight_closed/results")
        self.assertEqual(result["source"], lock())
        self.assertEqual(result["closed"], digest(old))
        self.assertEqual(result["abi_verified"]["bad_masks"], 21)
        self.assertEqual(result["abi_verified"]["single"]["per_backend"], 6305)
        for name in ("original","exchanged"):
            x = result[name]
            self.assertEqual(x["physical"], old[name]["physical"])
            panels = x["observed"]["panels"]
            self.assertEqual(x["original"], summarize(panels[:1]))
            self.assertEqual(x["reordered"], summarize(panels[1:]))
            self.assertEqual(len(panels), 17)
            for p, raw in zip(panels,old[name]["observed"]["panels"], strict=True):
                n = raw["stats"][4]
                self.assertEqual(p, [n, 16*n, 64*n, raw["stats"][5]])

    def test_clocks(self):
        for i, path in enumerate(("time","time_repeat")):
            t = read(path)
            self.assertEqual(t["reverse"], i)
            self.assertEqual(t["host_repeats"], HOST)
            self.assertEqual(t["driver_repeats"], NATIVE)
            for name in ("original","exchanged"):
                panels = t[name]["samples"]
                self.assertEqual(len(panels), 17)
                for p in panels:
                    self.assertEqual(len(p), 32)
                    for v in p.values():
                        self.assertEqual(len(v), 9)
                        self.assertTrue(all(w > 0 and c >= 0 for w, c in v))
