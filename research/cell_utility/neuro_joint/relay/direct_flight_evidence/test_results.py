import unittest
from .report import read
from .run import lock, digest
from .evidence import SCALE
from .experiment import summarize


class PublishedEvidence(unittest.TestCase):
    def test_certificates(self):
        results, old = read("results"), read("../direct_flight_offer/results")
        self.assertEqual(results["source"], lock())
        self.assertEqual(results["baseline"], digest(old))
        for name in ("original", "exchanged"):
            x = results[name]
            panels = x["observed"]["panels"]
            self.assertEqual(x["original"], summarize(panels[:1]))
            self.assertEqual(x["reordered"], summarize(panels[1:]))
            self.assertEqual(len(panels), 17)
            for r, prior in zip(panels, old[name]["observed"]["panels"], strict=True):
                notice, selective, full, queries, hidden, upper = r["costs"]
                self.assertGreaterEqual(notice, 42)
                self.assertEqual(selective, 13*queries)
                self.assertEqual(full, 42+8*hidden)
                payments = prior["values"][-1]
                self.assertLessEqual(max(v[1]+v[2] for v in prior["values"]), upper)
                self.assertEqual(r["before"], payments[-1])
                self.assertEqual(r["after"], [payments[-1]-notice-v for v in (0, selective, full)])
                self.assertEqual(sum(row[6][0] for row in r["intervals"]), SCALE*payments[-1])
                for row, share in zip(r["intervals"], prior["shares"], strict=True):
                    self.assertEqual(row[1], [8*share[0]]*2)
                    self.assertEqual(row[6], [8*share[2]]*2)
                    for p, q in ((0, 1), (2, 3), (4, 5), (5, 6)):
                        self.assertLessEqual(row[p][0], row[q][0])
                        self.assertGreaterEqual(row[p][1], row[q][1])
