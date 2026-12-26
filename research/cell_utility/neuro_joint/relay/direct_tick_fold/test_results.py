import unittest
from .run import root,lock,DOMAINS,LAGS
from .report import read


class CheckTotals(unittest.TestCase):
    def test_links(self):
        result = read("results.json")
        self.assertEqual(result["source"],lock())
        self.assertEqual(result["prior"],root(read("../direct_bit_pipe/results.json")))
        for d in DOMAINS:
            cases = result["panels"][d]
            for p in ("global","keyed"):
                for lag in LAGS:
                    old,one,fold,group = [cases[f"{p}/{lag}/{mode}"] for mode in ("old","single","fold","group")]
                    for key in ("actions","subscribed","lost","control","late"):
                        self.assertEqual(len({row[key] for row in (old,one,fold,group)}),1)
                    self.assertEqual(len({r["receipts"] for r in (one,fold,group)}),1)
                    self.assertEqual(fold["payload"],one["payload"])
                    self.assertEqual(fold["bundled"],group["bundled"])
                    self.assertEqual(one["total"]-fold["total"],fold["bundled"])
                    for row in (old,one,fold,group):
                        self.assertEqual(row["total"],row["forward"]+row["backward"])
                        self.assertEqual(row["total"],row["separate"]+row["payload"]+row["control"])

    def test_timing(self):
        for d in DOMAINS:
            for file in ("clock.json","clock_repeat.json"):
                rows = read(file)[d]["runs"]
                self.assertEqual(len(rows),40)
                for s in rows.values():
                    self.assertEqual(s["total"],s["setup"]+s["replay"]+s["teardown"])
                    self.assertGreater(s["workers"],0)


if __name__=="__main__":
    unittest.main()
