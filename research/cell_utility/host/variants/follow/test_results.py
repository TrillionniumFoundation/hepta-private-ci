"""Algebraic checks on the aggregate report. No archive or network is needed."""
import json
from pathlib import Path
import unittest


class FollowResults(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).parent
        self.data = json.loads((path/"results.json").read_bytes())
        self.u = self.data["utility"]
        self.rows = self.u["all"]
        self.old = json.loads((path.parent/"results.json").read_bytes())["utility"]["by_policy"]

    def test_baseline(self):
        for k in "MGR":
            item, before = self.rows[k+"0"], self.old[k+"2"]
            for new, old in (("full", "full"), ("wrong", "wrong"), ("orders", "order_reads"),
                             ("products", "inventory_reads"), ("empty", "refused"),
                             ("score", "score"), ("account", "account")):
                self.assertAlmostEqual(item[new], before[old])
        self.assertEqual(self.rows["N"]["score"], 0)

    def test_scope(self):
        self.assertEqual(len(self.rows), 23)
        counts = self.data["usage"]["audit"]
        for k, v in dict(folds=49, cases=102, conflicts=1, rankings=306,
                         initial_matches=306, paths=2244, scores=2346).items():
            self.assertEqual(counts[k], v)
        self.assertEqual(self.data["approvals"], dict(active_end=0, denied_after_wait=1))
        self.assertEqual(counts["waits"]+counts["paths"], counts["decisions"])
        self.assertEqual(counts["waits"], sum(x["waits"] for x in self.rows.values()))

    def test_matched(self):
        for kind in "MGRF":
            first = self.rows[kind+"0"]
            for delay in (1, 2):
                key = kind+str(delay)
                actual, stale = self.rows[key], self.rows[key+"t"]
                for k in ("missed", "waits", "products", "orders"):
                    self.assertEqual(actual[k], stale[k])
                seen = self.u["matched"][key]
                n = seen[key]["n"]
                self.assertEqual(n+actual["missed"], first["eligible"])
                self.assertEqual(seen[kind+"0"]["n"], n)
                self.assertEqual(seen[kind+"0"]["positive"], seen[key]["positive"])
                self.assertEqual(actual["waits"], first["eligible"]+
                                 (0 if delay == 1 else self.u["matched"][kind+"1"][kind+"1"]["n"]))
                if n:
                    for k in ("full", "wrong"):
                        self.assertEqual(seen[key][k], actual[k])
                        self.assertEqual(seen[kind+"0"][k], stale[k])

    def test_invoice(self):
        for scope, n in (("all", 102), ("no_conflict", 101)):
            for v in self.u[scope].values():
                self.assertEqual(v["n"], n)
                self.assertEqual(v["full"]+v["empty"]+v["wrong"], n)
                self.assertEqual(v["positive"], n-41)
                cents = 100*(v["full"]-v["wrong"])-v["waits"]-v["orders"]-v["products"]-2*v["missed"]
                self.assertAlmostEqual(cents/(100*n), v["score"])
        for pair, v in self.u["paired"].items():
            new, old = pair.split("-")
            self.assertAlmostEqual(v["task_delta"], self.rows[new]["score"]-self.rows[old]["score"])
            projected = (100*v["gross"]-v["read_delta"]-v["wait_delta"]-2*v["miss_delta"])/10200
            self.assertAlmostEqual(v["task_delta"], projected)

    def test_posthoc_domination(self):
        for scope in ("all", "no_conflict"):
            m, g, r = (self.u[scope][k+"1"] for k in "MGR")
            for key in ("orders", "products", "waits", "missed"):
                self.assertEqual(m[key], g[key])
                self.assertEqual(m[key], r[key])
            # A draw before observing the task. These are 5 times its expected counts.
            self.assertGreater(4*g["full"]+r["full"], 5*m["full"])
            self.assertLess(4*g["wrong"]+r["wrong"], 5*m["wrong"])
