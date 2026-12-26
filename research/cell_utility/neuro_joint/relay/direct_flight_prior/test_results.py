from unittest import TestCase
from .report import read
from .run import lock,digest,stream_lock


class Replay(TestCase):
    def test_input(self):
        freeze = read("stream")
        self.assertEqual(freeze["source"],stream_lock())
        self.assertEqual(read()["previous"],digest(freeze))
        self.assertEqual(read()["source"],lock())
        for name in ("original","exchanged"):
            rows = read()[name]
            self.assertEqual(len(rows),17)
            for r,history in zip(rows,freeze[name]["traces"],strict=True):
                self.assertEqual(r["learning"]["mean"],r["learning"]["normalized"])
                self.assertEqual(r["profiles"]["mean"],r["profiles"]["normalized"])
                first = r["learning"]["mean"]
                for v in r["learning"].values():
                    self.assertEqual(history["closes"],v["closes"])
                    self.assertEqual(v["cold"],first["cold"])
                    self.assertEqual(v["repeat"][0],first["repeat"][0])
                    self.assertEqual(sum(v["closes"]),v["cold"][0]+v["repeat"][0])

    def test_market(self):
        control = read("../direct_flight_cohort/results")
        for name in ("original","exchanged"):
            p = control[name]["observed"]["panels"]
            for observed,prior in zip(read()[name],p,strict=True):
                results = observed["profiles"]
                base = results["gate"]
                self.assertEqual(base["net"],prior["cycle_16"]["net"])
                self.assertEqual(base["sales"],prior["cycle_16"]["sales"])
                for v in results.values():
                    self.assertEqual(v["net"],1000*v["sales"]-v["up"]-v["down"]-v["fee"]-sum(v["wire"]))
                    self.assertLessEqual(v["sales"],v["transmitted"])
                    self.assertLessEqual(v["transmitted"],v["pre"])
                    self.assertLessEqual(v["pre"],results["complete"]["pre"])
                    self.assertLessEqual(base["pre"],v["pre"])
                    self.assertLessEqual(v["background"],511)
                    self.assertEqual(v["net32"],v["net"]-32*v["writes"])
                    self.assertEqual(v["sales"],base["sales"]+v["recovered"]-v["lost"])
