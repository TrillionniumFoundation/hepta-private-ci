"""Aggregate and scheduler invariants. Runs without the raw dataset or Cargo."""
from copy import deepcopy
from fractions import Fraction
import json
import unittest

import optical_sync as sync


class OpticalAggregate(unittest.TestCase):
    def setUp(self):
        self.previous = sync.prior()

    def test_accounting(self):
        self.assertEqual(sync.audit(self.previous), {
            "generated": 5106, "motion_checked": 5106, "same_start_end_ok": 0,
            "translation_ok": 0, "speed_infeasible": 5106, "decoder_pairs_checked": 15,
        })

    def test_historical_probe(self):
        p = self.previous["native_external_check"]
        self.assertEqual((p["n"], p["exact_class"], p["exact_spike_counts"]), (8, 8, 8))
        for tag, vals in {"scan_theta": (1320, 1183), "agreement": (1219, 1101),
                          "static": (1321, 1182)}.items():
            rows = self.previous["routes"][tag]["reads"]
            self.assertEqual(tuple(rows[k]["all_stages_correct"] for k in
                ("edited_and_external", "original_voice_and_external")), vals)

    def test_reject_inconsistent_claims(self):
        # Denominators, transmitted errors, synchronization, per-digit totals,
        # source population, reference condition labels and conditional rates.
        for path in ("total", "suppressed", "generation.unique_output_digest_count",
                     "kinematics.joint", "timing.common_start_end_within_tolerance",
                     "reads.edited_and_pen.agree_wrong_image",
                     "reads.edited_and_external.right_input_lost_motion_only",
                     "reads.original_voice_and_external.truth_given_agreement",
                     "by_digit.edited_and_pen.9.all_right",
                     "by_digit.edited_and_external.4.inputs"):
            with self.subTest(path=path):
                obj = deepcopy(self.previous)
                cur = obj["routes"]["scan_theta"]
                parts = path.split(".")
                for name in parts[:-1]:
                    cur = cur[name]
                cur[parts[-1]] += 1
                with self.assertRaises(ValueError):
                    sync.audit(obj)

    def test_caution_is_a_subset_at_count_level(self):
        r = self.previous["routes"]
        a, b = [r[k]["reads"]["edited_and_pen"] for k in ("scan_theta", "agreement")]
        self.assertEqual((a["intent_correct"]-b["intent_correct"],
                          a["agree_wrong_image"]-b["agree_wrong_image"]), (123, 159))
        self.assertEqual(b["issued"], self.previous["repeat_cautious_identical"])


class CompletionGrid(unittest.TestCase):
    def test_all_grid_residues_and_integer_errors(self):
        # Include off-grid motion end times. Full continuous guarantee is by
        # interval monotonicity. Every possible integer jitter is also tested.
        n = 3000
        for z in range(2*sync.SLOT):
            end = n+24000+Fraction(z, 2)
            shift = sync.release(end, n)
            self.assertIsNotNone(shift)
            self.assertEqual(shift % sync.SLOT, 0)
            nominal = shift+n-end
            self.assertLess(nominal-sync.SLOT, sync.RESERVE)
            for err in range(-sync.RESERVE, sync.RESERVE+1):
                self.assertTrue(0 <= nominal+err <= sync.TOL)

    def test_digital_edge(self):
        self.assertEqual(sync.release(24000, 8000), 16160)
        self.assertEqual(sync.release(Fraction(24000001, 1000), 8000), 16240)
        self.assertEqual(sync.release(Fraction(23999999, 1000), 8000), 16160)

    def test_infeasible(self):
        self.assertIsNone(sync.release(1, 600))  # cannot start before motion
        self.assertIsNone(sync.release(20000, 10000, reserve=201))
        # A 21 ms budget is not uniformly possible on a 10 ms grid.
        impossible = [k for k in range(80) if sync.release(24000+k, 8000, reserve=168) is None]
        self.assertEqual(len(impossible), 15)
        for args in ((1., 0), (-2., 10), (1., 1, 2, 0), (1., 1, -1, 10)):
            with self.assertRaises(ValueError):
                sync.release(*args)

    def test_published_schedule(self):
        path = sync.HERE/"optical_sync_results.json"
        r = json.loads(path.read_text())
        self.assertEqual(r["program_sha256"], sync.digest((sync.HERE/"optical_sync.py").read_bytes()))
        self.assertEqual(r["original_results_sha256"], sync.ORIGINAL_SHA)
        self.assertEqual(r["audit"], sync.audit(sync.prior()))
        self.assertEqual((r["grid_samples"], r["relative_error_budget_samples"],
                          r["end_tolerance_samples"], r["sample_rate_hz"]), (80, 160, 400, 8000))
        self.assertEqual(r["source_conditions"], 120)
        self.assertEqual(r["renders"], 240)
        self.assertEqual(r["physical_actions_or_playback"], 0)
        self.assertEqual(r["output_duration_or_signal_changes"], 0)
        self.assertEqual(r["reconstructed_route_metrics_and_ordered_hashes"], sorted(sync.TASKS))
        for tag, v in {"controlled": r["controlled"], **r["reused_route_weighting"]}.items():
            self.assertEqual(v["n"], 120 if tag == "controlled" else sync.TASKS[tag][0])
            self.assertEqual(v["new_plan_meets_old_goal"], 0)
            self.assertEqual(v["simultaneous_start_and_end_possible"], 0)
            self.assertEqual(v["new_completion_window_robust_ok"], v["n"])
            self.assertGreaterEqual(v["earliest_completion_error"]["min_ms"], 0)
            self.assertLessEqual(v["latest_completion_error"]["max_ms"], 50)
            self.assertGreater(v["speed_only_joint_lower_bound"]["min_ms"], 50)
            self.assertEqual(v["unreserved_plan_can_finish_early"], v["n"])


if __name__ == "__main__":
    unittest.main()
