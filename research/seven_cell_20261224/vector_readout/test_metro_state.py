"""Synthetic-only checks of canonical data identity and pre-update state semantics."""

import csv
import gzip
import hashlib
import io
import json
import math
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np

from metro_state import COLUMNS, FeatureStream, fit_statistics, load_archive, windows


def synthetic(n=420):
    t = np.arange(n, dtype=np.float64)
    rows = np.column_stack((280 + np.sin(t / 9) + t / 80, t % 5,
                            np.zeros(n), (3 * t) % 101, 1000 + t + 5 * np.sin(t / 8)))
    rows[180, 4] = 9000
    return rows


def stream(S, N, stats):
    return FeatureStream(S, N, stats["keep"], stats["m0"], stats["s0"])


def scalar_features(rows, t, S, keep, m, v, s0):
    width = 16 if S == 0 else 168
    z = [[max(-1., min(1., (float(rows[r, j]) - m[k]) /
                      (4 * max(math.sqrt(v[k]), .1 * s0[k]))))
          for k, j in enumerate(keep)] for r in range(t - width + 1, t + 1)]
    out = []
    for block in range(6):
        for k in range(len(keep)):
            a = [row[k] for row in z]
            options = [a[-1], math.fsum(a[-16:]) / 16, (a[-1] - a[-16]) / 2]
            options += ([math.fsum(a[-4:]) / 4, math.fsum(a[-8:]) / 8,
                         (a[-1] - a[-5]) / 2] if S == 0 else
                        [math.fsum(a[-24:]) / 24, math.fsum(a) / 168,
                         (a[-1] - a[-25]) / 2])
            out.append(options[block])
    return out


class MetroStateTests(unittest.TestCase):
    def test_archive_duplicates_conflicts_invalid_and_hashes(self):
        records = [("03", [10, 1, 0, 5, 30]), ("00", [0, 0, 0, 10, 10]),
                   ("01", [4, 2, 0, 30, 20]), ("02", [6, 3, 0, 40, 25]),
                   ("00", [4, 2, 0, 30, 10]), ("01", [4, 2, 0, 30, 21]),
                   ("bad", [1, 2, 3, 4, 5]), ("04", [1, "nan", 3, 4, 5]),
                   ("05", [1, "", 3, 4, 5])]
        text = io.StringIO(newline="")
        writer = csv.writer(text)
        writer.writerow(["date_time", *COLUMNS])
        for hour, values in records:
            writer.writerow([f"2017-03-12 {hour}:00:00", *values])
        raw = text.getvalue().encode()
        with tempfile.TemporaryDirectory() as tmp:
            previous = None
            for suffix in (".csv", ".csv.gz"):
                path = Path(tmp) / "synthetic.zip"
                with zipfile.ZipFile(path, "w") as archive:
                    archive.writestr("fixture" + suffix, gzip.compress(raw, mtime=0)
                                     if suffix.endswith("gz") else raw)
                rows, clock, meta = load_archive(path)
                np.testing.assert_array_equal(rows, [[2, 1, 0, 20, 10], [6, 3, 0, 40, 25], [10, 1, 0, 5, 30]])
                np.testing.assert_array_equal(np.diff(clock), [7200, 3600])
                self.assertEqual([meta[k] for k in ("source_rows", "invalid_rows", "conflict_rows", "duplicate_rows_merged", "canonical_rows")], [9, 3, 2, 1, 3])
                self.assertEqual(meta["csv_sha256"], hashlib.sha256(raw).hexdigest())
                self.assertEqual(meta["archive_sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
                if previous is not None:
                    self.assertEqual(meta["canonical_sha256"], previous)
                previous = meta["canonical_sha256"]
            with zipfile.ZipFile(path, "a") as archive:
                archive.writestr("ambiguous.csv", raw)
            with self.assertRaises(ValueError):
                load_archive(path)

    def test_global_endpoints_gap_and_segment_boundaries(self):
        clock = np.arange(700, dtype=np.int64) * 3600
        np.testing.assert_array_equal(windows(clock, 0, 174), [167])
        self.assertEqual(len(windows(clock, 0, 173)), 0)
        np.testing.assert_array_equal(windows(clock, 1, 180), [173])
        clock[390:] += 7200
        expected = [t for t in range(167, 694, 6) if t - 167 >= 220 and t + 6 < 680
                    and all(int(clock[i + 1]) - int(clock[i]) == 3600 for i in range(t - 167, t + 6))]
        np.testing.assert_array_equal(windows(clock, 220, 680), expected)
        self.assertTrue(expected)

    def test_fit_only_column_selection_and_population_scale(self):
        rows = synthetic()
        fit = fit_statistics(rows[:80])
        self.assertEqual((fit["keep"], fit["removed"], fit["traffic_pos"]), ([0, 1, 3, 4], [2], 3))
        for k, j in enumerate(fit["keep"]):
            mean = math.fsum(float(x) for x in rows[:80, j]) / 80
            sd = math.sqrt(math.fsum((float(x) - mean) ** 2 for x in rows[:80, j]) / 80)
            self.assertAlmostEqual(fit["s0"][k], sd, places=12)
        rows[80:] = 1e8
        self.assertEqual(fit_statistics(rows[:80]), fit)
        rows[:80, 4] = 7
        with self.assertRaises(ValueError):
            fit_statistics(rows[:80])

    def test_all_four_features_against_scalar_history_reference(self):
        rows = synthetic(250)
        fit, alpha = fit_statistics(rows[:80]), 1 - 2 ** (-1 / 24)
        for S in (0, 1):
            for N in (0, 1):
                state = stream(S, N, fit)
                m, s0 = list(fit["m0"]), list(fit["s0"])
                v = [s * s for s in s0]
                clips = 0
                for t, row in enumerate(rows):
                    emit = (t - 167) % 6 == 0
                    out = state.step(row, t * 3600, emit=emit)
                    self.assertEqual(out["features"] is not None, emit and t >= 167)
                    self.assertAlmostEqual(out["anchor"], m[-1], places=11)
                    self.assertAlmostEqual(out["scale"], max(math.sqrt(v[-1]), .1 * s0[-1]), places=11)
                    if out["features"] is not None:
                        np.testing.assert_allclose(out["features"], scalar_features(rows, t, S, fit["keep"], m, v, s0), rtol=2e-13, atol=2e-13)
                        clips += int(out["clip_high"].sum() + out["clip_low"].sum())
                    if N:
                        for k, j in enumerate(fit["keep"]):
                            delta = float(row[j]) - m[k]
                            m[k], v[k] = m[k] + alpha * delta, (1 - alpha) * (v[k] + alpha * delta ** 2)
                self.assertGreater(clips, 0)
                self.assertEqual(len(state.history), 16 if S == 0 else 168)

    def test_prefix_invariance_and_owned_history(self):
        rows = synthetic(300)
        changed = rows.copy()
        changed[211:] *= 10
        fit = fit_statistics(rows[:80])
        for S in (0, 1):
            for N in (0, 1):
                a, b = stream(S, N, fit), stream(S, N, fit)
                tail_changed = False
                for t in range(len(rows)):
                    x, y = a.step(rows[t], t * 3600), b.step(changed[t], t * 3600)
                    if x["features"] is not None:
                        if t <= 210:
                            self.assertEqual(x["features"].tobytes(), y["features"].tobytes())
                        else:
                            tail_changed |= x["features"].tobytes() != y["features"].tobytes()
                    if t == 210:
                        self.assertEqual(a.snapshot(), b.snapshot())
                self.assertTrue(tail_changed)
                before = json.dumps(a.snapshot(), allow_nan=False)
                saved = rows[-1].copy()
                rows[-1] *= 2
                self.assertEqual(json.dumps(a.snapshot(), allow_nan=False), before)
                rows[-1] = saved

    def test_json_restore_is_bit_exact_and_gap_restarts(self):
        rows, fit = synthetic(), fit_statistics(synthetic()[:80])
        for S in (0, 1):
            for N in (0, 1):
                a = stream(S, N, fit)
                a = FeatureStream.restore(json.loads(json.dumps(a.snapshot(), allow_nan=False)))
                for t in range(203):
                    a.step(rows[t], t * 3600)
                b = FeatureStream.restore(json.loads(json.dumps(a.snapshot(), allow_nan=False)))
                for t in range(203, 250):
                    x, y = a.step(rows[t], t * 3600), b.step(rows[t], t * 3600)
                    self.assertEqual(x["features"].tobytes(), y["features"].tobytes())
                    self.assertEqual(a.m.tobytes() + a.v.tobytes(), b.m.tobytes() + b.v.tobytes())
                fresh = stream(S, N, fit)
                for t in range(250, 418):
                    x, y = a.step(rows[t], (t + 2) * 3600), fresh.step(rows[t], (t + 2) * 3600)
                    self.assertEqual(x["anchor"], y["anchor"])
                    self.assertEqual(x["features"] is None, t < 417)
                    if x["features"] is not None:
                        self.assertEqual(x["features"].tobytes(), y["features"].tobytes())
                self.assertEqual(a.gap_count, 1)

    def test_callback_precedes_commit_and_failure_has_no_reuse(self):
        rows = synthetic()
        state = stream(0, 1, fit_statistics(rows[:80]))
        called = []
        for t in range(169):
            before = state.m.copy()
            def callback(out):
                self.assertEqual(state.m.tobytes(), before.tobytes())
                self.assertEqual(out["anchor"], before[-1])
                called.append(t)
                return out["anchor"] + out["scale"] / 8
            out = state.step(rows[t], t * 3600, emit=t != 168, on_emit=callback)
            if t == 167:
                self.assertEqual(out["prediction"], out["anchor"] + out["scale"] / 8)
        self.assertEqual(called, [167])
        self.assertFalse(np.array_equal(state.m, before))
        def fail(_):
            raise ArithmeticError("synthetic prediction failure")
        with self.assertRaises(ArithmeticError):
            state.step(rows[169], 169 * 3600, on_emit=fail)
        with self.assertRaises(RuntimeError):
            state.snapshot()
        with self.assertRaises(RuntimeError):
            state.step(rows[170], 170 * 3600)


if __name__ == "__main__":
    unittest.main(verbosity=2)
