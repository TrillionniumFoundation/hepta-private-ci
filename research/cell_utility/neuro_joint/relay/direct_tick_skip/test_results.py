import unittest
from .run import root,lock,DOMAINS,LAGS
from .report import read


class Check(unittest.TestCase):
    def test_counts(self):
        result = read("results.json")
        self.assertEqual(result["source"],lock())
        self.assertEqual(result["prior"],root(read("../direct_tick_fold/results.json")))
        for d in DOMAINS:
            rows = result["panels"][d]
            for r in rows.values():
                self.assertEqual(r["total"],r["forward"]+r["backward"])
                self.assertEqual(r["total"],r["control"]+r["assignment"]+r["payload"])
                self.assertEqual(r["delivered"]+r["lost"],r["subscriptions"])
                self.assertLessEqual(r["missed_before_last"],r["deferred"])
                self.assertEqual(r["frames"]["out_assign"],r["zero_poll"]+r["one_poll"]+r["multiple"])
            for p in ("global","keyed"):
                for lag in LAGS:
                    choices = [rows[f"{p}/{lag}/{m}"] for m in ("eager","guard","one")]
                    for key in ("actions","delivered_values","subscriptions","late"):
                        self.assertEqual(len({a[key] for a in choices}),1)
                    self.assertEqual(choices[0]["deferred"],0)
                    self.assertEqual(choices[-1]["polls"],choices[-1]["rounds"])

    def test_timing(self):
        for file in ("clock.json","clock_repeat.json"):
            for d in DOMAINS:
                runs = read(file)[d]["runs"]
                self.assertEqual(len(runs),31)
                for r in runs.values():
                    self.assertEqual(r["total"],r["setup"]+r["replay"]+r["teardown"])
                    self.assertGreater(r["workers"],0)


if __name__=="__main__":
    unittest.main()
