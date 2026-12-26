import unittest
from .run import root,lock,DOMAINS
from .report import read,LAGS


class QueryResults(unittest.TestCase):
    def setUp(self):
        self.d = read("decisions.json")
        self.r = read("results.json")

    def test_links(self):
        self.assertEqual(self.d["source"],lock())
        self.assertEqual(self.r["source"],lock())
        self.assertEqual(self.r["prior"],root(self.d))

    def test_queries(self):
        for d in DOMAINS:
            paths = self.d["roster"][d]["profiles"]
            result = self.r["outcomes"][d]
            for mode in ("global","keyed"):
                for lag in LAGS:
                    i,j = [f"{mode}/{lag}/{which}" for which in ("first","last")]
                    for k in ("pivots","minima","max_certificate","unique_pivots","offline_lower"):
                        self.assertEqual(result[i][k],result[j][k])
                    self.assertEqual(paths[i]["actions"],paths[j]["actions"])
                    for key in (i,j):
                        c = paths[key]["counts"]
                        n,m,a = c["calls"],c["purchases"],c["subscribe_until"]
                        self.assertEqual(n,c["returned"]+c["late"]+c["forever_lost"])
                        self.assertEqual(c["free_schedule"],4*m)
                        self.assertEqual(c["ready_identified_stop"],4*m+2*a)
                        self.assertEqual(c["ready_ordered_stop"],4*m+a)
                        self.assertLessEqual(result[key]["offline_lower"],m)
                        self.assertLessEqual(m,c["returned"])
                        self.assertEqual(result[key]["used"],m)
                        self.assertEqual(c["after_cap"],0)
                        if lag is None:
                            self.assertEqual(m,0)


if __name__=="__main__":
    unittest.main()
