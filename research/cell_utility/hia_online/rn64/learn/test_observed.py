from fractions import Fraction as F
from unittest import TestCase
from budget159.reproduce import read
from .core import HERE


class EndToEnd(TestCase):
    def test_core(self):
        native = read(HERE,"native.json")
        run = read(HERE,"verified.json")
        self.assertEqual(run["steps"],63233039)
        self.assertTrue(run["matches"])
        self.assertEqual(run["expected"]["values"],[0])
        for name,item in zip(("input","scratch","output"),run["expected"]["buffers"],strict=True):
            self.assertEqual(native["8"][name+"_sha256"],item["sha256"])
        for k,case in native.items():
            self.assertLess(case["max_abs_projected_difference"],4.e-14)
            self.assertEqual(case["different_words"],147)
            self.assertTrue(case["projected"])
            self.assertLess(case["certificate"]["unconstrained_gap_upper"],3.e-28)
            edit = read(HERE,"writeback.json")["cells"+k]
            self.assertEqual(edit["changed"],147)
            self.assertLessEqual(F(edit["squared"]),F(708199901541993,1125899906842624)**2)

    def test_behavior(self):
        outcomes = read(HERE,"results.json")
        self.assertEqual({k:v["worlds"] for k,v in outcomes.items()},dict(shared=256,dominance=1024))
        for table in outcomes.values():
            self.assertEqual(set(table["statistics"]),{"cells1","cells2","cells4","cells8"})
            for row in table["statistics"].values():
                different = [n for k,n in row.items() if k.endswith("_mismatch")]
                self.assertEqual(different,[0]*6)
        self.assertEqual(outcomes["dominance"]["statistics"]["cells8"]["routed_changes"],7)
        self.assertEqual(len(read(HERE,"timing.json")["rotations"]),9)
