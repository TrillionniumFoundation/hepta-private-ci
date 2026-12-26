"""Regression tests on published aggregates, independent of access to the dialogue archive."""
import json
import unittest

import numpy as np

from ..hierarchy.fit import program as inherited
from .fit import DIRECT, HERE, program, wire
from .gate import GATES
from .panels import G, SEED
from .scoring import DRAWS


def read(name):
    return json.loads((HERE/(name + ".json")).read_text())


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report, cls.frozen = read("results"), read("training")

    def test_program_and_archive(self):
        self.assertEqual(self.frozen["program"], program())
        self.assertEqual(read("../hierarchy/training")["program"], inherited())
        self.assertEqual(self.frozen["archive"], self.report["archive"])
        self.assertEqual(self.frozen["rounds"], 32)
        self.assertEqual(self.report["draws"], DRAWS)
        for n in (6, 9, 15):
            self.assertEqual(self.frozen["wire"][str(n)], wire(n))
            self.assertEqual(wire(n)["candidate_downlink"], n*14*321*8)

    def test_exposure(self):
        view = read("exposure")
        self.assertEqual(view["target_overlap"], 2)
        audit = self.frozen["inputs"]["exposure"]
        for name, count in view["summary"].items():
            self.assertEqual(count, audit[name])
        self.assertEqual(audit["removed_first"] + audit["after_first"], 16142)
        self.assertEqual(audit["after_first"] - audit["removed_full"], audit["all_clean"])
        self.assertEqual(audit["all_clean"] - audit["prior_receiver"], audit["retained"])
        self.assertEqual(audit["later_call"], 3000)
        self.assertEqual(audit["exact_exposure"], 0)
        rows = view["service_summary"]
        self.assertEqual(len(rows), G)
        self.assertTrue(all(r["residual"] == 0 for r in rows))
        self.assertEqual(sum(r["excluded_first"] for r in rows), audit["removed_first"])
        self.assertGreaterEqual(sum(r["after_first_calls"] for r in rows), audit["later_call"])

    def test_panels(self):
        for key, (n, size) in {"test": (6, 1078), "dev": (9, 1197)}.items():
            m = self.frozen["inputs"]["targets"][key]
            r = self.report["panels"][key]
            self.assertEqual((m["sources"], m["held"], m["support"]), (n, size, n*16))
            self.assertEqual((m["prior_overlap"], m["repeated"]), (0, 0))
            self.assertEqual((r["sources"], r["dialogues"]), (n, size))
            self.assertEqual(set(r["metrics"]), set(DIRECT+GATES))
            self.assertEqual(len(r["ranks"]["sources"]), n)
            self.assertAlmostEqual(r["ranks"]["mean"], np.mean(r["ranks"]["sources"]))
            self.assertAlmostEqual(r["oracle_gain"] + r["oracle_brier"], r["metrics"]["no_group"]["brier"])
            for arm in ("no_group", "hard", "fixed_group"):
                self.assertLessEqual(r["oracle_brier"], r["metrics"][arm]["brier"]+1e-12)

    def test_selection_accounting(self):
        for p in self.report["panels"].values():
            for name, row in p["activation"].items():
                self.assertAlmostEqual(row["coverage"], np.mean(row["by_source"]))
                self.assertAlmostEqual(row["actual"], p["metrics"]["no_group"]["brier"] -
                                       p["metrics"][name]["brier"])
                self.assertAlmostEqual(row["oof"]-row["actual"], row["optimistic"])
                self.assertLessEqual(row["weight_mean"], row["coverage"])
                for key in ("oof", "gain"):
                    value = row["active_"+key]
                    self.assertAlmostEqual((value or 0.)*row["coverage"],
                                           row["actual" if key == "gain" else "oof"])
            self.assertEqual(p["activation"]["fixed_group"]["coverage"], 1.)

    def test_bootstrap_replay(self):
        for p in self.report["panels"].values():
            n = p["sources"]
            draws = np.random.default_rng([SEED, n]).multinomial(n, np.full(n, 1/n), DRAWS)
            for arm, row in p["metrics"].items():
                if arm == "sparse":
                    continue
                diff = row["versus"]
                values = np.array(diff["by_source"])
                self.assertEqual(values.size, n)
                self.assertAlmostEqual(diff["gain"], values.mean())
                self.assertAlmostEqual(diff["gain"], row["brier"]-p["metrics"]["sparse"]["brier"])
                self.assertEqual(diff["wins"], int((values > 0).sum()))
                q = np.quantile(draws @ values / n, [.0125, .025, .975])
                np.testing.assert_allclose(q, [diff["lower_0125"], *diff["interval_95"]])
                self.assertEqual(diff["passed"], bool(diff["gain"] >= .001 and
                                                      diff["wins"] > n/2 and q[0] > 0.))
        for key, passed in self.report["gates"].items():
            self.assertEqual(passed, all(p["metrics"][key]["versus"]["passed"]
                                         for p in self.report["panels"].values()))
