"""Artificial histories only: exact replacement, causality and R5 state identity."""
import copy
import json
import unittest

import numpy as np

from metro_r5_state import SeasonalFeatureStream, new_state
from metro_state import FeatureStream, fit_statistics


def fixture(count=430):
    t = np.arange(count, dtype=np.float64)
    return np.column_stack((280 + np.sin(t / 9), 1 + t % 4,
                            np.zeros(count), (7 * t) % 101,
                            1000 + t + 9 * np.sin(t / 11)))


def bits(value):
    return np.asarray(value, dtype=np.float64).tobytes()


class R5StateTests(unittest.TestCase):
    def test_A_exact_original_B_exactly_two_coordinates_and_target_alignment(self):
        rows = fixture(260)
        stats = fit_statistics(rows[:80])
        self.assertEqual((stats["keep"], stats["traffic_pos"]), ([0, 1, 3, 4], 3))
        a, b = new_state("A", stats), new_state("B", stats)
        original = FeatureStream(1, 0, stats["keep"], stats["m0"], stats["s0"])
        width, j = len(stats["keep"]), stats["traffic_pos"]
        selected = [4 * width + j, 5 * width + j]
        other = [k for k in range(6 * width) if k not in selected]
        emitted = 0
        for t, row in enumerate(rows):
            emit = (t - 167) % 6 == 0
            x, y, z = [state.step(row, t * 3600, emit=emit) for state in (a, b, original)]
            self.assertEqual(x["features"] is None, not emit or t < 167)
            if x["features"] is None:
                continue
            emitted += 1
            self.assertEqual(len(x["features"]), 24)
            self.assertEqual(bits(x["features"]), bits(z["features"]))
            self.assertEqual(bits(x["features"][other]), bits(y["features"][other]))
            raw = rows[[t - 167, t - 162], 4]
            expected = np.clip((raw - y["anchor"]) / (4 * y["scale"]), -1, 1)
            self.assertEqual(bits(y["features"][selected]), bits(expected))
            self.assertIsNone(x["retrieval_clip_low"])
        self.assertGreater(emitted, 0)
        self.assertEqual(a.snapshot()["base"], b.snapshot()["base"])

    def test_summary_collision_is_resolved_only_at_the_intended_weekly_slot(self):
        rows = np.tile([280., 1., 0., 50., 1000.], (168, 1))
        rows[:, 4] += np.arange(168)
        configuration = ([0, 1, 3, 4], [280., 1., 50., 1000.], [10., 1., 20., 64.])
        for start, coordinate in ((0, 19), (5, 23)):
            changed = rows.copy()
            changed[start, 4] += 8
            changed[start + 1, 4] -= 8
            result = {}
            for arm in ("A", "B"):
                for name, data in (("base", rows), ("changed", changed)):
                    state = SeasonalFeatureStream(arm, *configuration)
                    for t, row in enumerate(data):
                        out = state.step(row, t * 3600, emit=t == 167)
                    result[arm, name] = out["features"]
            self.assertEqual(bits(result["A", "base"]), bits(result["A", "changed"]))
            changed_positions = np.flatnonzero(result["B", "base"] != result["B", "changed"]).tolist()
            self.assertEqual(changed_positions, [coordinate])
            self.assertEqual(result["B", "changed"][coordinate] - result["B", "base"][coordinate], 8 / 256)

    def test_lag_clipping_and_one_hot_units(self):
        rows = fixture(168)
        stats = fit_statistics(rows[:80])
        rows[0, 4], rows[5, 4] = -1e9, 1e9
        state = new_state("B", stats)
        for t, row in enumerate(rows):
            out = state.step(row, t * 3600, emit=t == 167)
        np.testing.assert_array_equal(out["retrieval_clip_low"], [True, False])
        np.testing.assert_array_equal(out["retrieval_clip_high"], [False, True])
        np.testing.assert_array_equal(out["features"][[19, 23]], [-1., 1.])
        restored = out["anchor"] + out["scale"] * 4 * out["features"][[19, 23]]
        np.testing.assert_array_equal(restored, out["anchor"] + 4 * out["scale"] * np.array([-1., 1.]))
        self.assertFalse(np.array_equal(restored, rows[[0, 5], 4]))

    def test_future_mutation_cannot_change_prefix_or_owned_history(self):
        rows = fixture(300)
        changed = rows.copy()
        changed[221:] += 1_000_000
        stats = fit_statistics(rows[:80])
        for arm in ("A", "B"):
            a, b = new_state(arm, stats), new_state(arm, stats)
            tail_changed = False
            for t in range(len(rows)):
                x, y = a.step(rows[t], t * 3600), b.step(changed[t], t * 3600)
                if x["features"] is not None:
                    if t <= 220:
                        self.assertEqual(bits(x["features"]), bits(y["features"]))
                        self.assertEqual((x["anchor"], x["scale"]), (y["anchor"], y["scale"]))
                    else:
                        tail_changed |= bits(x["features"]) != bits(y["features"])
                if t == 220:
                    self.assertEqual(a.snapshot(), b.snapshot())
            self.assertTrue(tail_changed)
            before = json.dumps(a.snapshot(), allow_nan=False)
            mutable = rows[-1].copy()
            a.step(mutable, 300 * 3600, emit=False)
            after = json.dumps(a.snapshot(), allow_nan=False)
            mutable[:] = 9e12
            self.assertEqual(after, json.dumps(a.snapshot(), allow_nan=False))
            self.assertNotEqual(before, after)

    def test_json_restore_bitwise_gap_reset_and_schema_refusal(self):
        rows, stats = fixture(), fit_statistics(fixture()[:80])
        for arm in ("A", "B"):
            a = new_state(arm, stats)
            a = SeasonalFeatureStream.restore(json.loads(json.dumps(a.snapshot(), allow_nan=False)))
            for t in range(203):
                a.step(rows[t], t * 3600)
            snapshot = json.loads(json.dumps(a.snapshot(), allow_nan=False))
            b = SeasonalFeatureStream.restore(snapshot)
            for t in range(203, 250):
                x, y = a.step(rows[t], t * 3600), b.step(rows[t], t * 3600)
                self.assertEqual(bits(x["features"]), bits(y["features"]))
                self.assertEqual(a.snapshot(), b.snapshot())
            fresh = new_state(arm, stats)
            for t in range(250, 418):
                x, y = a.step(rows[t], (t + 2) * 3600), fresh.step(rows[t], (t + 2) * 3600)
                self.assertEqual(x["features"] is None, t < 417)
                if x["features"] is not None:
                    self.assertEqual(bits(x["features"]), bits(y["features"]))
            self.assertEqual(a.gap_count, 1)
            for key, value in (("schema", "wrong"), ("arm", "C")):
                wrong = copy.deepcopy(snapshot)
                wrong[key] = value
                with self.assertRaises(ValueError):
                    SeasonalFeatureStream.restore(wrong)
            wrong = copy.deepcopy(snapshot)
            wrong["base"]["N"] = 1
            with self.assertRaisesRegex(ValueError, "S1/N0"):
                SeasonalFeatureStream.restore(wrong)

    def test_replacement_precedes_external_callback_and_failure_is_not_reusable(self):
        rows, stats = fixture(172), fit_statistics(fixture()[:80])
        state, calls = new_state("B", stats), []
        for t in range(169):
            def callback(out):
                self.assertTrue(state._busy)
                self.assertEqual(state.last_clock, t * 3600)
                expected = np.clip((rows[t - 167, 4] - out["anchor"]) / (4 * out["scale"]), -1, 1)
                self.assertEqual(out["features"][19], expected)
                with self.assertRaises(RuntimeError):
                    state.snapshot()
                calls.append(t)
                return "prediction-before-step-completion"
            out = state.step(rows[t], t * 3600, emit=t != 168, on_emit=callback)
            if t == 167:
                self.assertEqual(out["prediction"], "prediction-before-step-completion")
        self.assertEqual(calls, [167])
        def fail(_):
            raise ArithmeticError("synthetic callback failure")
        with self.assertRaises(ArithmeticError):
            state.step(rows[169], 169 * 3600, on_emit=fail)
        with self.assertRaises(RuntimeError):
            state.snapshot()
        with self.assertRaises(RuntimeError):
            state.step(rows[170], 170 * 3600)


if __name__ == "__main__":
    unittest.main(verbosity=2)
