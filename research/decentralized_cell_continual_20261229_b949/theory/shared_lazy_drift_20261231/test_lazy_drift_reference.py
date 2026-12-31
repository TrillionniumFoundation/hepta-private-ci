"""Twelve predetermined finite controls; no model or scientific fit is run."""
from dataclasses import replace
from fractions import Fraction
import json
import sys
import unittest

from lazy_drift_reference import (
    Advance, Bucket, Clock, Edit, LedgerError, MAX_SAMPLES, MAX_U64, Row,
    advance, new_clock, new_row, view,
)

COUNTS = {"binary_prefixes": 0, "binary_complete_paths": 0}
BUCKET = Bucket(71, 4, 19, 2, 3)


def edit_for(clock, a, row_id=None):
    return Edit(clock.bucket, clock.tick, clock.cumulative, a, row_id)


class LazyDriftControls(unittest.TestCase):
    def rejected(self, code, operation):
        with self.assertRaises(LedgerError) as caught:
            operation()
        self.assertEqual(str(caught.exception), code)

    def test_01_materialize_old_count_before_new_sample(self):
        clock = Clock(BUCKET, 3, 3)
        row = Row(BUCKET, 7, 10, 16, 1, 1)
        self.assertEqual(view(clock, row), Row(BUCKET, 7, 10, 36, 3, 3))
        result = advance(clock, edit_for(clock, 1, 7), row)
        self.assertEqual(result, Advance(Clock(BUCKET, 4, 4),
                                       Row(BUCKET, 7, 11, 47, 4, 4)))

    def test_02_unsampled_rows_need_no_eager_write(self):
        clock = new_clock(BUCKET)
        sampled = Row(BUCKET, 7, 2, 0, 0, 0)
        untouched = Row(BUCKET, 8, 3, 0, 0, 0)
        original = untouched
        result = advance(clock, edit_for(clock, 2, 7), sampled)
        self.assertEqual(view(result.clock, untouched), Row(BUCKET, 8, 3, 6, 1, 2))
        result = advance(result.clock, edit_for(result.clock, 5, 7),
                         result.sampled_row)
        self.assertEqual(view(result.clock, untouched), Row(BUCKET, 8, 3, 21, 2, 7))
        self.assertEqual(untouched, original)

    def test_03_long_gap_clips_before_multiplication(self):
        bucket = replace(BUCKET, radius_bits=20)
        q = 1 << 20
        clock = Clock(bucket, MAX_U64 // q + 1, MAX_U64)
        row = Row(bucket, 7, MAX_SAMPLES, 13, 0, 0)
        result = view(clock, row)
        self.assertEqual(result, Row(bucket, 7, MAX_SAMPLES, MAX_SAMPLES * q,
                                     clock.tick, clock.cumulative))
        self.assertLess(result.drift_units, 1 << 50)
        self.assertGreater(MAX_SAMPLES * clock.cumulative, MAX_U64)

    def test_04_repeated_zero_edit_samples_dilute_saturation(self):
        clock = new_clock(BUCKET)
        row = Row(BUCKET, 7, 10, 80, 0, 0)
        radii = [Fraction(row.drift_units, 8 * row.samples)]
        for count in (11, 12, 13):
            result = advance(clock, edit_for(clock, 0, 7), row)
            clock, row = result.clock, result.sampled_row
            self.assertEqual(row, Row(BUCKET, 7, count, 80, count - 10, 0))
            radii.append(Fraction(row.drift_units, 8 * row.samples))
        self.assertEqual(radii, [Fraction(1), Fraction(10, 11),
                                 Fraction(5, 6), Fraction(10, 13)])

    def test_05_new_empty_row_excludes_prior_edits(self):
        clock = Clock(BUCKET, 17, 17)
        row = new_row(clock, 7)
        self.assertEqual(row, Row(BUCKET, 7, 0, 0, 17, 17))
        result = advance(clock, edit_for(clock, 8))
        self.assertEqual(view(result.clock, row), Row(BUCKET, 7, 0, 0, 18, 25))
        result = advance(result.clock, edit_for(result.clock, 3, 7), row)
        self.assertEqual(result.sampled_row, Row(BUCKET, 7, 1, 3, 19, 28))

    def test_06_reject_invalid_domains_and_prefixes(self):
        for bucket in (replace(BUCKET, outcomes=0), replace(BUCKET, outcomes=17),
                       replace(BUCKET, radius_bits=21), replace(BUCKET, epoch=-1),
                       replace(BUCKET, radius_bits=True)):
            self.rejected("InvalidBucket", lambda bucket=bucket: new_clock(bucket))
        self.rejected("InvalidClock", lambda: new_row(Clock(BUCKET, 0, 1), 7))
        clock = Clock(BUCKET, 1, 1)
        good = Row(BUCKET, 7, 2, 1, 0, 0)
        for row in (replace(good, samples=MAX_SAMPLES + 1),
                    replace(good, drift_units=17),
                    replace(good, samples=0),
                    replace(good, saved_cumulative=1),
                    replace(good, samples=True), replace(good, row_id=-1)):
            self.rejected("InvalidRow", lambda row=row: view(clock, row))
        self.rejected("InvalidDrift", lambda: advance(clock, edit_for(clock, 9)))
        self.rejected("InvalidBucket", lambda: advance(
            Clock(replace(BUCKET, outcomes=0), 0, 0), edit_for(clock, 0)))
        fields = ("clock_id", "epoch", "bucket_id", "outcomes", "radius_bits")
        for good_bucket, convert in ((BUCKET, float), (Bucket(1, 1, 1, 1, 1), bool)):
            current = new_clock(good_bucket)
            row = new_row(current, 7)
            request = edit_for(current, 0)
            for field in fields:
                bad_bucket = replace(good_bucket, **{field: convert(getattr(good_bucket, field))})
                self.assertEqual(bad_bucket, good_bucket)
                self.rejected("InvalidBucket", lambda bad_bucket=bad_bucket: view(
                    current, replace(row, bucket=bad_bucket)))
                self.rejected("InvalidBucket", lambda bad_bucket=bad_bucket: advance(
                    current, replace(request, bucket=bad_bucket)))

    def test_07_reject_bucket_expected_clock_and_sample_binding(self):
        clock = new_clock(BUCKET)
        row = new_row(clock, 7)
        for bucket in (replace(BUCKET, clock_id=72), replace(BUCKET, epoch=5),
                       replace(BUCKET, bucket_id=20), replace(BUCKET, outcomes=3),
                       replace(BUCKET, radius_bits=4)):
            self.rejected("Binding", lambda bucket=bucket: view(clock, replace(row, bucket=bucket)))
            self.rejected("Binding", lambda bucket=bucket: advance(
                clock, replace(edit_for(clock, 0), bucket=bucket)))
        for request in (replace(edit_for(clock, 0), expected_tick=1),
                        replace(edit_for(clock, 0), expected_cumulative=1)):
            self.rejected("Binding", lambda request=request: advance(clock, request))
        self.rejected("Binding", lambda: advance(clock, edit_for(clock, 0, 8), row))
        self.rejected("Binding", lambda: advance(clock, edit_for(clock, 0), row))
        self.rejected("Binding", lambda: advance(clock, edit_for(clock, 0, 7)))

    def test_08_reject_rewinds_and_impossible_intervals(self):
        row = Row(BUCKET, 7, 1, 0, 2, 2)
        self.rejected("Rollback", lambda: view(Clock(BUCKET, 1, 3), row))
        row = replace(row, saved_tick=1, saved_cumulative=4)
        self.rejected("Rollback", lambda: view(Clock(BUCKET, 2, 3), row))
        row = replace(row, saved_tick=2, saved_cumulative=0)
        self.rejected("StepEnvelope", lambda: view(Clock(BUCKET, 3, 17), row))
        self.rejected("StepEnvelope", lambda: view(Clock(BUCKET, 2, 1), row))

    def test_09_overflow_and_sample_limit_are_atomic(self):
        clock = Clock(BUCKET, MAX_U64 // 8 + 1, MAX_U64)
        original = clock
        self.rejected("ArithmeticOverflow", lambda: advance(clock, edit_for(clock, 1)))
        self.assertEqual(clock, original)
        clock = Clock(BUCKET, MAX_U64, 0)
        self.rejected("ArithmeticOverflow", lambda: advance(clock, edit_for(clock, 0)))
        clock = new_clock(BUCKET)
        row = Row(BUCKET, 7, MAX_SAMPLES, 0, 0, 0)
        before = (clock, row, edit_for(clock, 0, 7))
        self.rejected("SampleLimit", lambda: advance(before[0], before[2], before[1]))
        self.assertEqual((clock, row, edit_for(clock, 0, 7)), before)

    def test_10_zero_edits_and_materialization_compose(self):
        clock = new_clock(BUCKET)
        row = Row(BUCKET, 7, 4, 1, 0, 0)
        first = advance(clock, edit_for(clock, 3))
        saved = view(first.clock, row)
        second = advance(first.clock, edit_for(first.clock, 2))
        self.assertEqual(view(second.clock, saved), view(second.clock, row))
        self.assertEqual(view(second.clock, view(second.clock, row)),
                         view(second.clock, row))
        zero = advance(second.clock, edit_for(second.clock, 0))
        self.assertEqual(view(zero.clock, row), Row(BUCKET, 7, 4, 21, 3, 5))

    def test_11_two_row_binary_paths_match_eager_and_history(self):
        bucket = replace(BUCKET, radius_bits=1)
        counters = {"binary_prefixes": 0, "binary_complete_paths": 0}

        def visit(clock, rows, laws, counts, units, history, remaining):
            for sampled in (None, 0, 1):
                for law0 in range(3):
                    for law1 in range(3):
                        next_laws = (law0, law1)
                        a = max(abs(next_laws[j] - laws[j]) for j in range(2))
                        selected = None if sampled is None else rows[sampled]
                        row_id = None if selected is None else selected.row_id
                        result = advance(clock, edit_for(clock, a, row_id), selected)
                        next_rows, next_counts = list(rows), list(counts)
                        next_history = list(history)
                        if sampled is not None:
                            next_rows[sampled] = result.sampled_row
                            next_counts[sampled] += 1
                            next_history[sampled] = history[sampled] + (laws[sampled],)
                        next_units = tuple(min(2 * next_counts[j],
                                               units[j] + next_counts[j] * a)
                                           for j in range(2))
                        for j in range(2):
                            current = view(result.clock, next_rows[j])
                            expected = Row(bucket, j + 1, next_counts[j], next_units[j],
                                           result.clock.tick, result.clock.cumulative)
                            self.assertEqual(current, expected)
                            true_units = sum(abs(old - next_laws[j])
                                             for old in next_history[j])
                            mean_numerator = abs(sum(next_history[j])
                                                 - next_counts[j] * next_laws[j])
                            self.assertLessEqual(mean_numerator, true_units)
                            self.assertLessEqual(true_units, current.drift_units)
                        counters["binary_prefixes"] += 1
                        if remaining == 1:
                            counters["binary_complete_paths"] += 1
                        else:
                            visit(result.clock, tuple(next_rows), next_laws,
                                  tuple(next_counts), next_units, tuple(next_history),
                                  remaining - 1)

        for law0 in range(3):
            for law1 in range(3):
                clock = new_clock(bucket)
                rows = (new_row(clock, 1), new_row(clock, 2))
                visit(clock, rows, (law0, law1), (0, 0), (0, 0), ((), ()), 2)
        self.assertEqual(counters, {"binary_prefixes": 6804, "binary_complete_paths": 6561})
        COUNTS.update(counters)

    def test_12_incorrect_order_counterexamples(self):
        clock = Clock(BUCKET, 1, 1)
        row = Row(BUCKET, 7, 1, 0, 0, 0)
        actual = advance(clock, edit_for(clock, 0, 7), row).sampled_row
        bad_increment_then_catch_up = min(2 * 8, 0 + 2 * 1)
        self.assertEqual(actual.drift_units, 1)
        self.assertEqual(bad_increment_then_catch_up, 2)
        clock = new_clock(BUCKET)
        empty = new_row(clock, 7)
        actual = advance(clock, edit_for(clock, 8, 7), empty).sampled_row
        bad_current_edit_at_old_n = min(1 * 8, 0 + 0 * 8)
        self.assertEqual(actual.drift_units, 8)
        self.assertEqual(bad_current_edit_at_old_n, 0)
        self.assertLess(bad_current_edit_at_old_n, abs(0 - 8))


if __name__ == "__main__":
    if not __debug__ or sys.flags.optimize != 0:
        raise RuntimeError("optimized controls are not admitted")
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(LazyDriftControls)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    summary = dict(schema="hepta.shared-lazy-drift.controls.v1",
                   status="passed" if result.wasSuccessful() else "failed",
                   tests=result.testsRun, failures=len(result.failures),
                   errors=len(result.errors), skipped=len(result.skipped), **COUNTS,
                   scientific_forwards=0, scientific_fits=0, natural_samples=0)
    print(json.dumps(summary, sort_keys=True))
    raise SystemExit(0 if result.wasSuccessful() else 1)

