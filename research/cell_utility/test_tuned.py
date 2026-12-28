import hashlib
import io
import json
from pathlib import Path
import struct
import unittest
from unittest.mock import patch
import zipfile

import numpy as np

import tuned as t


def record(a, b, accuracy=.98, mse=.01):
    return dict(first_step={"98": a, "95_fit": b},
                trace=[dict(dev_accuracy=accuracy, dev_mse=mse)])


def run(first, ms):
    return dict(first={goal: first for goal in t.GOALS},
                trace=[dict(total_ms=[ms]*3, dev_accuracy=.95, fit=.09)])


class RateTests(unittest.TestCase):
    def test_no_dev_member_needed_for_selection_inputs(self):
        payload = io.BytesIO()
        x = np.random.default_rng(0).normal(size=(5999, 40)).astype("<f4")
        with zipfile.ZipFile(payload, "w") as z:
            data = struct.pack(">8sIII", b"HCSNI01\0", 5999, 8, 10)
            z.writestr("inputs/fit_inputs.bin", data+x.tobytes()+bytes(5999))
        raw = payload.getvalue()
        with patch.object(t.h, "SHA", hashlib.sha256(raw).hexdigest()):
            (train, _, _, _), inv = t.inner_data(raw)
        self.assertEqual(inv["train"] + inv["validation"], 5999)
        np.testing.assert_allclose(train[:, :-1].mean(axis=0), 0, atol=1e-12)
        np.testing.assert_allclose(train[:, :-1].std(axis=0), 1, atol=1e-12)

    def test_duplicate_rows_never_cross_split(self):
        rows = np.repeat(np.arange(500).reshape(100, 5), 3, axis=0)
        labels = np.zeros(len(rows), int)
        (train, _, valid, _), _ = t.split(rows, labels)
        self.assertFalse(set(train[:, 0]) & set(valid[:, 0]))
        self.assertEqual(len(train) % 3, 0)
        self.assertEqual(len(valid) % 3, 0)
        (permuted, _, _, _), _ = t.split(rows[::-1], labels)
        np.testing.assert_allclose(permuted[::-1], train)

    def test_miss_then_speed_then_endpoint(self):
        miss = t.rank_key([record(None, 1, 1.)], .005)
        slow = t.rank_key([record(120, 120)], .01)
        fast = t.rank_key([record(100, 120)], .04)
        precise = t.rank_key([record(100, 120, .99)], .04)
        self.assertTrue(precise < fast < slow < miss)

    def test_learning_rate_restored_on_abort(self):
        before = t.h.LR
        with self.assertRaises(ValueError), t.rate(.04):
            self.assertEqual(t.h.LR, .04)
            raise ValueError()
        self.assertEqual(t.h.LR, before)

    def test_tuning_cost_includes_failed_run_and_shared_pairs_only(self):
        a, b = t.METHODS
        trials = {1: {a: {"0.02": run(0, 10)}, b: {"0.02": run(0, 5)}},
                  2: {a: {"0.02": run(None, 20)}, b: {"0.02": run(0, 6)}}}
        result = t.aggregate(trials, {a: .02, b: .02}, {a: 50, b: 100})
        self.assertEqual(result["methods"][a]["thresholds"]["98"]["cost_per_success_ms"], 80)
        paired = result["paired"]["98"]
        self.assertEqual(paired["paired"], 1)
        self.assertEqual(paired["bp_over_profiled"], dict(fit_only=2., over_1=60/105, over_5=20/25))

    def test_archive_selection_and_crossings(self):
        saved = json.loads(Path(__file__).with_name("tuned_results.json").read_bytes())
        self.assertEqual(saved["source"], hashlib.sha256(Path(t.__file__).read_bytes()).hexdigest())
        for method in t.METHODS:
            by_rate = saved["inner"]["arms"][method]["trials"]
            self.assertEqual({float(k) for k in by_rate}, set(t.GRID))
            for trials in by_rate.values():
                self.assertEqual([r["seed"] for r in trials], list(t.INNER))
                for row in trials:
                    for name, (accuracy, bound) in saved["goals"].items():
                        successes = [v["step"] for v in row["trace"]
                                     if v["dev_accuracy"] >= accuracy
                                     and (bound is None or v["fit"] <= bound)]
                        self.assertEqual(row["first_step"][name], min(successes, default=None))
            ranked = min(t.rank_key(records, float(lr)) for lr, records in by_rate.items())
            self.assertEqual(saved["selected"][method], ranked[-1])
            for by_method in saved["runs"].values():
                self.assertEqual({float(k) for k in by_method[method]}, {t.DEFAULT, ranked[-1]})

    def test_default_selected_once(self):
        seen = []
        a, b = t.METHODS

        def timed(_, seed, method):
            seen.append((method, seed, t.h.LR))
            return method

        with (patch.object(t.h, "timed", side_effect=timed),
              patch.object(t.h, "combine", side_effect=lambda x: x)):
            t.refit(None, {a: .02, b: .01})
        self.assertEqual(len(seen), 3*len(t.h.SEEDS)*t.h.REPEATS)
        self.assertEqual({rate for method, _, rate in seen if method == a}, {.02})
        self.assertEqual({rate for method, _, rate in seen if method == b}, {.02, .01})


if __name__ == "__main__":
    unittest.main()
