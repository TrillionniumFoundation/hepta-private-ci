"""Reconstruct actor statistics and the shared-price checks from the reports."""
from hashlib import sha256
import json
from pathlib import Path
import unittest

import allocation as s
from allocation import np

HERE = Path(__file__).resolve().parent


def load(name):
    return json.loads((HERE / name).read_text())


class Reports(unittest.TestCase):
    def common(self, name, design, size):
        r = load(name)
        expected = load("../pair_results.json")
        self.assertEqual(r["design_sha256"], sha256((HERE / design).read_bytes()).hexdigest())
        self.assertEqual(len(r["fitted"]), 10)
        for key, model in r["fitted"].items():
            self.assertEqual(model["generator"], expected["fitted"][key]["generator"])
        for key in ("additional", "reference"):
            row = r[key]
            names = list(row["CE"])
            actors = np.asarray(row["actor_moments"])
            self.assertEqual(actors.shape, (27, len(names)))
            self.assertLess(row["max_frontier_error"], 1.e-12)
            self.assertLess(row["max_output_error"], 1.e-12)
            self.assertEqual(row["n_actors"], 27)
            self.assertLessEqual(row["actual_linear_mac_each"], 80000 * size * row["counts"]["groups"])
            self.assertAlmostEqual(row["CE"]["A"], expected[key]["CE"]["A"], places=12)
            self.assertTrue(np.all(actors[:, -1, None] <= actors[:, :-1] + 1.e-12))
            ce = np.log(actors.mean(0)) / 1.5
            np.testing.assert_allclose(ce, list(row["CE"].values()), rtol=0, atol=1.e-13)
            idx = np.random.default_rng(4112026).integers(27, size=(20000, 27))
            boot = np.log(actors[idx].mean(1))/1.5
            for diff, triple in row["differences"].items():
                a, b = [names.index(v) for v in diff.split("-")]
                calc = [ce[a]-ce[b], *np.quantile(boot[:, a] - boot[:, b], [.025,.975])]
                np.testing.assert_allclose(calc, triple, atol=1.e-13, rtol=0)
            self.assertEqual(len(row["per_model"]), 10)
            count = row["counts"]
            self.assertLessEqual(count["H_better_G"] + count["H_worse_G"], count["H_G_groups"])
            self.assertLessEqual(count["H_G_first"], size*count["H_G_groups"])
        return r

    def test_four(self):
        r = self.common("results.json", "DESIGN.md", 4)
        self.assertEqual((r["full_routes"], r["prices"], r["reachable_routes"], r["first_menus"]),
                         (83521, 311, 42027, 9105))
        dev = np.mean([record["dev"] for record in r["fitted"].values()], axis=0)
        np.testing.assert_allclose(dev, r["calibration"]["moments"])
        self.assertEqual(r["calibration"]["selected"], r["calibration"]["grid"][dev.argmin()])
        for name in ("additional", "reference"):
            count = r[name]["counts"]
            self.assertEqual(count["F_A_changed"], count["F_breaks_pair_cap"])
            self.assertEqual(count["F_A_changed"], count["F_improves_objective"])
            self.assertLessEqual(count["first_candidates"], count["price_candidates"])

    def test_eight(self):
        r = self.common("eight_results.json", "EIGHT_DESIGN.md", 8)
        smaller = load("results.json")
        self.assertEqual(r["calibration"]["inherited"], smaller["calibration"]["selected"])
        for name in ("additional", "reference"):
            row = r[name]
            count = row["counts"]
            self.assertLessEqual(count["first_candidates"], count["split_candidates"])
            self.assertLessEqual(count["split_candidates"], count["full_candidates"])
            self.assertAlmostEqual(row["CE"]["Q"], smaller[name]["CE"]["F"], places=12)

