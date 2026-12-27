import unittest
from fractions import Fraction as F
from .codec import MODES
from .report import read


class Test(unittest.TestCase):
    def test_accounting(self):
        counts,_ = read()
        for d,summary in counts.items():
            for rule,panel in summary["rules"].items():
                n = panel["previous"]["state_queries"]
                old = panel["previous"]["bytes"]
                for mode,row in panel["modes"].items():
                    c = row["counts"]
                    self.assertEqual(n,c["frames"])
                    self.assertEqual(n,c["retry_accepted"])
                    self.assertEqual(n,c["external_signal_accepted"])
                    self.assertEqual(0,c["closed_accepted"])
                    self.assertEqual(c["retry_bytes"],c["payload"]+panel["previous"]["delta"]+2*n)
                    self.assertEqual(c["external_signal_bytes"],c["retry_bytes"])
                    self.assertEqual(c["closed_bytes"],c["retry_bytes"])
                    self.assertEqual(row["first"],c["payload"]+row["shared"]+15)
                    self.assertEqual(row["raw_if_missing"],old+n+15)
                    self.assertEqual(row["denied"],15)
                    for k,r in row["rates"].items():
                        self.assertEqual(F(r["ready"]),row["warm"]+F(15,int(k)))
                        self.assertEqual(F(r["cold"])-F(r["ready"]),
                            F(summary["database_bytes"] if mode in ("patch","patch_zlib","mixed") else 0,int(k)))
                best = panel["modes"]["mixed"]["counts"]
                self.assertEqual(sum(best.get("format/"+m,0) for m in MODES),n)
                for mode in MODES[:-1]:
                    self.assertLessEqual(best["payload"],panel["modes"][mode]["counts"]["payload"]+n)

    def test_clocks(self):
        counts,timing = read()
        for d,t in timing.items():
            self.assertEqual(t["requests"],counts[d]["rules"]["state_normal"]["previous"]["state_queries"])
            self.assertEqual(set(t["modes"]),set(MODES))
            for mode,job in t["modes"].items():
                for k in ("cpu","wall"):
                    times = [[v[k] for v in job[label]["raw_ns"]] for label in ("encode","decode","combined")]
                    self.assertTrue(all(len(a)==7 for a in times))
                    self.assertEqual(times[2],[a+b for a,b in zip(*times[:2],strict=True)])
                    self.assertEqual(sorted(times[2])[3],job["combined"]["median_ns"][k])
