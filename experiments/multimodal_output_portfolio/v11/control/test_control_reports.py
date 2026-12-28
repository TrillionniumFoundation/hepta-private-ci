"""Reconstruct the paired estimates without accessing any media or model."""
from hashlib import sha256
import json
from pathlib import Path
import unittest
import quartet as q
from quartet import np
import pair_value as p

ROOT = Path(__file__).resolve().parent


def read(name):
    return json.loads((ROOT / name).read_text())


def digest(name):
    return sha256((ROOT / name).read_bytes()).hexdigest()


class Reports(unittest.TestCase):
    def verify(self, row):
        self.assertLess(row["max_error"], 1.e-12)
        names = list(row["CE"])
        moments = np.asarray(row["actor_moments"])
        self.assertEqual(moments.shape, (27, len(names)))
        self.assertGreaterEqual(moments.min(), 1.)
        est = np.log(np.mean(moments, axis=0)) / q.ETA
        np.testing.assert_allclose(est, list(row["CE"].values()), rtol=0, atol=1.e-13)
        rng = np.random.default_rng(4112026)
        draws = rng.integers(27, size=(20000, 27))
        ce = np.log(moments[draws].mean(1)) / q.ETA
        for compare, triple in row["differences"].items():
            a, b = [names.index(k) for k in compare.split("-")]
            actual = [est[a] - est[b], *np.quantile(ce[:, a] - ce[:, b], [.025, .975])]
            np.testing.assert_allclose(actual, triple, rtol=0, atol=1.e-13)

    def test_quartets(self):
        r = read("results.json")
        self.assertEqual(r["design_sha256"], digest("DESIGN.md"))
        self.assertEqual(r["linear_mac"], 302528)
        self.assertEqual(r["generator_mac"], q.GEN)
        self.assertEqual(len(r["fitted"]), 10)
        calib = r["calibration"]
        self.assertEqual(calib["selected"], calib["grid"][np.argmin(calib["moments"])])
        for key, count in (("additional", 1620), ("reference", 5010)):
            row = r[key]
            self.verify(row)
            self.assertEqual(row["quartets"], count)
            self.assertEqual(row["actual_linear_mac_each"], count * 302528)
            change = row["changes"]
            self.assertLessEqual(change["C_better_B"] + change["C_worse_B"],
                                 change["quartets_C_B"])
            self.assertLessEqual(change["first_C_B"], 4 * change["quartets_C_B"])
            self.assertTrue(all(row["per_model"][k]["oracle-C"] <= 1.e-12 for k in r["fitted"]))

    def test_pair_budget(self):
        r = read("pair_results.json")
        other = read("results.json")
        self.assertEqual(r["design_sha256"], digest("PAIR_DESIGN.md"))
        np.testing.assert_array_equal(r["prices"], p.PRICES)
        np.testing.assert_array_equal(r["exposed"], p.EXPOSED)
        for model, state in r["fitted"].items():
            self.assertEqual(state["generator"], other["fitted"][model]["generator"])
            self.assertEqual(state["preparation"], other["fitted"][model]["preparation"])
        calib = r["calibration"]
        self.assertEqual(calib["selected"], calib["grid"][np.argmin(calib["dev_minus_stop"])])
        for key in ("additional", "reference"):
            row = r[key]
            self.verify(row)
            counts = row["counts"]
            self.assertEqual(counts["pairs"], row["n"] * 3 * 10 // 2)
            self.assertEqual(row["actual_linear_mac_each"], int(p.PRICES @ row["price_counts"]))
            self.assertEqual(counts["exposed"], int(p.EXPOSED @ row["price_counts"]))
            self.assertLessEqual(counts["first_pairs_C_B"], counts["exposed"])
            self.assertEqual(len(set(row["active"].values())), 1)

    def test_margin(self):
        r = read("margin_results.json")
        original = read("pair_results.json")
        self.assertTrue(r["exploratory"])
        self.assertEqual(r["baseline_sha256"], digest("pair_results.json"))
        grid = np.array(r["calibration"]["dev_minus_stop"])
        late = grid[:, 0].argmin()
        first = grid[late].argmin()
        self.assertEqual(r["calibration"]["late"], r["calibration"]["grid"][late])
        self.assertEqual(r["calibration"]["first"], r["calibration"]["grid"][first])
        for name in ("additional", "reference"):
            row = r[name]
            self.verify(row)
            self.assertEqual(row["linear_mac_each"], original[name]["actual_linear_mac_each"])
            np.testing.assert_allclose(np.array(row["actor_moments"])[:, :3],
                                       np.array(original[name]["actor_moments"])[:, :3])

    def test_all_pair_stability(self):
        r = read("stability_results.json")
        self.assertTrue(r["exploratory"])
        for name, sha in r["reference_sha256"].items():
            self.assertEqual(sha, digest(name))
        for name, count in (("additional", 1512), ("reference", 14814)):
            row = r[name]
            self.verify(dict(row, max_error=row["max_replay_error"]))
            self.assertEqual(row["ordered_pairs"], count)
            self.assertTrue(all(s >= 0 for s in row["pairing_sd_delta_method"].values()))
            m = np.asarray(row["actor_moments"])
            self.assertTrue(np.all(m[:, 9] <= m[:, 8] + 1.e-12))
            self.assertTrue(np.all(m[:, 8:9] <= m[:, 5:8] + 1.e-12))
            self.assertTrue(np.all(m[:, 5:8] <= m[:, [0, 2, 4]] + 1.e-12))

