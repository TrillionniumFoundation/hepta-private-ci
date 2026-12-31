"""Controls for read-only interval interpretation, not native performance tests."""
import copy
import unittest

import analyze_existing_phase_edges as edges


class EdgeReadbackTests(unittest.TestCase):
    def setUp(self):
        self.native = {"started_ns": 10, "ended_ns": 40, "wall_ns": 30}
        self.before = {"sample_started_ns": 12, "sample_ended_ns": 15, "sample_wall_ns": 3}
        self.after = {"sample_started_ns": 30, "sample_ended_ns": 34, "sample_wall_ns": 4}

    def test_disjoint_wall_partition_and_bracket(self):
        row = edges.partition(self.native, self.before, self.after)
        self.assertEqual([row[k] for k in ["before_first_sample_ns", "first_sample_ns",
                         "between_samples_ns", "second_sample_ns", "after_last_sample_ns"]], [2, 3, 15, 4, 6])
        self.assertEqual(row["outside_counter_sample_envelope_ns"], 8)
        self.assertEqual(row["minimum_counter_read_separation_ns"], 15)
        self.assertEqual(row["maximum_counter_read_separation_ns"], 22)
        self.assertEqual(row["gap_cause"], "unknown_without_thread_scheduler_evidence")

    def test_missing_sample_is_unknown(self):
        self.assertEqual(edges.partition(self.native, None, self.after)["state"], "unknown")

    def test_missing_clock_is_unknown(self):
        self.after["sample_ended_ns"] = None
        self.assertEqual(edges.partition(self.native, self.before, self.after)["state"], "unknown")

    def test_overlapping_sample_windows_reject(self):
        self.after["sample_started_ns"] = 14
        with self.assertRaises(ValueError):
            edges.partition(self.native, self.before, self.after)

    def test_native_wall_mismatch_rejects(self):
        self.native["wall_ns"] = 31
        with self.assertRaises(ValueError):
            edges.partition(self.native, self.before, self.after)

    def test_sample_wall_mismatch_rejects(self):
        self.before["sample_wall_ns"] = 2
        with self.assertRaises(ValueError):
            edges.partition(self.native, self.before, self.after)

    def test_zero_duration_is_observed_zero(self):
        zero = {"sample_started_ns": 10, "sample_ended_ns": 10, "sample_wall_ns": 0}
        row = edges.partition({"started_ns": 10, "ended_ns": 10, "wall_ns": 0}, zero, zero)
        self.assertEqual(row["state"], "observed_wall_partition")
        self.assertEqual(row["after_last_sample_ns"], 0)

    def test_negative_and_boolean_clock_reject(self):
        for bad in [-1, True, "10"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                native = copy.deepcopy(self.native)
                native["started_ns"] = bad
                edges.partition(native, self.before, self.after)

    def test_duplicate_json_key_rejects(self):
        with self.assertRaises(ValueError):
            edges.decode('{"clock": 1, "clock": 2}')

    def test_duplicate_native_phase_rejects(self):
        with self.assertRaises(ValueError):
            edges.phase_map([{"phase": "work"}, {"phase": "work"}])

    def test_missing_worker_endpoint_is_unknown(self):
        self.assertIsNone(edges.difference(None, 1))
        with self.assertRaises(ValueError):
            edges.difference(2, 3)


if __name__ == "__main__":
    unittest.main()
