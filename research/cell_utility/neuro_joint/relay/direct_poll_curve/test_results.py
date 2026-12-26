import unittest
from .run import DOMAINS,lock,root
from .report import read
from .sweep import HOUR


class Tests(unittest.TestCase):
    def test_links(self):
        a = read("decisions.json")
        b = read("results.json")
        self.assertEqual(a["source"],lock())
        self.assertEqual(b["source"],lock())
        self.assertEqual(b["prior"],root(a))
        for d in DOMAINS:
            for k in ("global","keyed"):
                self.assertEqual(a["panels"][d][k]["pieces"],b["panels"][d][k]["segments"])

    def test_widths(self):
        for groups in read("results.json")["panels"].values():
            for result in groups.values():
                for tests in result["contrasts"].values():
                    for t in tests.values():
                        widths = [0]*3
                        prev = None
                        for right,sign in t["span"]:
                            if prev is not None:
                                self.assertGreater(right,prev)
                            widths[sign+1] += right-(prev or 0)
                            prev = right
                        self.assertEqual(prev,HOUR)
                        self.assertEqual(t["width"],widths)
                        self.assertEqual(sum(widths),HOUR)
                contrast = result["contrasts"]["mass_minus_upper"]
                self.assertEqual(contrast["polls"],contrast["rounds"])


if __name__=="__main__":
    unittest.main()
