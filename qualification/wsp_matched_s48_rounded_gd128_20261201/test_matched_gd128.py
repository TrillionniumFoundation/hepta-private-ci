"""Two public controls for the DRAFT matched rounded exact-gradient method.

No original arrays, NumPy, model, DP, optimizer restart, or alternate method.
This file is source only until a separately frozen once-only control owner.
"""
from fractions import Fraction as F
import json
import struct
import time
import unittest
import matched_gd128 as G


class PublicStop(RuntimeError):
    pass


def record(name, started, details):
    cpu, wall = started
    value = dict(control=name, status="PASS", details=details,
                 self_cpu_before_record=time.process_time()-cpu,
                 wall_before_record=time.monotonic()-wall,
                 original_inputs=0, model_or_DP=0,
                 final_record_and_process_tail_in_outer_wait4=True)
    print(json.dumps(value, sort_keys=True, separators=(",", ":")), flush=True)


class MatchedControls(unittest.TestCase):
    def test_1_exact_target_endpoint_and_omitted_constraint(self):
        started = time.process_time(), time.monotonic()
        # Independent hand calculation: first row Lbar=1 and eta=1.
        # The omitted second row is not in the residual objective.
        A = ((F(1), F(0)), (F(0), F(1)))
        inner = (F(1, 4), F(1, 8)+F(1, 1 << 55))
        parent, anchor = (F(1), F(0)), (F(0), F(1, 8))
        original = (A, inner, parent, anchor)
        audit = {}
        result = G.rounded_gd(A, inner, inner, parent, anchor, (0,),
                              budget=lambda: None, audit=audit)
        selected_delta = F(1, 4)+F(7, 1 << 54)
        expected_c = selected_delta+F(1, 1 << 1075)
        self.assertEqual(audit["targets"], [expected_c])
        self.assertEqual(audit["rate"]["frobenius_squared"], 1)
        self.assertEqual(result["rate_word"], 0x3ff0000000000000)
        self.assertEqual(audit["current_delta"], (selected_delta, F(1, 8)))
        self.assertEqual(audit["final_residual"], [-F(1, 1 << 1075)])
        self.assertEqual(result["final_objective"], F(1, 1 << 2151))
        self.assertEqual(result["cumulative_iterate_rounding_L1"], F(1, 1 << 1068))
        self.assertEqual(len(audit["trajectory"]), 128)
        for i, row in enumerate(audit["trajectory"], 1):
            self.assertEqual(row["iteration"], i)
            self.assertEqual(row["delta_words"],
                             (0x3fd0000000000007, 0x3fc0000000000000))
        self.assertEqual(struct.unpack("<2Q", result["represented_Q"]),
                         (0x3ff4000000000002, 0x3fc0000000000000))
        self.assertEqual(audit["raw_slacks"], [F(7, 1 << 54), -F(1, 1 << 55)])
        self.assertEqual(audit["represented_slacks"],
                         [F(1, 1 << 51), -F(1, 1 << 55)])
        for name in ("raw_endpoint", "represented_endpoint"):
            self.assertEqual(result[name]["negative_rows"], (1,))
            self.assertTrue(result[name]["within_B0_coordinate_box"])
            self.assertTrue(result[name]["within_B0_l2_ball"])
            self.assertTrue(result[name]["within_original_l2_ball"])
        self.assertFalse(result["accepted_recorded_inner_cell"])
        self.assertFalse(result["accepted_matched_B0_comparator_domain"])
        self.assertFalse(result["accepted_original_R0"])
        self.assertEqual(result["status"], "COMPLETE")
        self.assertEqual(audit["status"], "RETURNED")
        self.assertEqual((audit["iterations_completed"],
                          audit["gradient_components_completed"],
                          audit["iterate_RN_completed"],
                          audit["final_RN_completed"],
                          audit["rows_completed"]), (128, 256, 256, 2, 2))
        # Independent source-loop accounting for n=2,d=2,k=1:
        # 29 setup +128*21 steps +8 final residual/loss +4 finalQ
        # +10 two domains +20 two slack systems =2759.
        self.assertEqual(audit["arithmetic"]["primitive_attempts"], 2759)
        self.assertEqual(audit["arithmetic"]["primitives_completed"], 2759)
        self.assertEqual((A, inner, parent, anchor), original)
        record("exact_target_endpoint_and_omitted_constraint", started,
               dict(iterations=128, iterate_words=256, final_Q_words=2,
                    rational_primitives=2759, exact_selected_loss="2^-2151",
                    exact_omitted_slack="-2^-55", COMPLETE_is_acceptance=False,
                    full_original_657_census_executed=False))

    def test_2_downward_rate_and_failure_prefixes(self):
        started = time.process_time(), time.monotonic()
        A = ((F(1), F(0)), (F(0), F(2)))
        inner = (F(1, 4), F(1, 4))
        parent, anchor = (F(1), F(0)), (F(0), F(1, 8))
        audit = {}
        def stop_after_first_complete_iteration():
            if audit.get("iterations_completed", 0) == 1:
                raise PublicStop("fixed first-complete-step public cutoff")
        with self.assertRaises(PublicStop):
            G.rounded_gd(A, inner, inner, parent, anchor, (0, 1),
                         budget=stop_after_first_complete_iteration, audit=audit)
        self.assertEqual(audit["status"], "FAILED_PREFIX")
        self.assertEqual(audit["error_type"], "PublicStop")
        self.assertEqual(audit["rate"]["frobenius_squared"], 5)
        self.assertEqual(audit["rate"]["exact_reciprocal"], F(1, 5))
        self.assertEqual(audit["rate"]["nearest_word"], 0x3fc999999999999a)
        self.assertEqual(audit["rate"]["rate_word"], 0x3fc9999999999999)
        self.assertEqual(audit["rate"]["decrement_count"], 1)
        self.assertLess(audit["rate"]["exact_rate"], F(1, 5))
        self.assertLessEqual(audit["rate"]["bound_product"], 1)
        self.assertEqual(audit["iterations_completed"], 1)
        self.assertEqual(len(audit["trajectory"]), 1)
        self.assertEqual(len(audit["trajectory"][0]["delta_words"]), 2)
        self.assertEqual(audit["iterate_RN_completed"], 2)
        self.assertEqual(audit["final_RN_completed"], 0)
        self.assertEqual(audit["arithmetic"]["primitive_attempts"], 74)
        self.assertEqual(audit["arithmetic"]["primitives_completed"], 74)
        self.assertNotIn("final_words", audit)
        # Same fixed tiny fixture: refusal on the cumulative-error addition,
        # before the complete-step marker, retains both already derived words.
        capped = {}
        with self.assertRaises(G.ArithmeticLimit):
            G.rounded_gd(A, inner, inner, parent, anchor, (0, 1),
                         budget=lambda: None, audit=capped, operation_cap=73)
        self.assertEqual(capped["status"], "FAILED_PREFIX")
        self.assertEqual(capped["iterations_completed"], 0)
        self.assertEqual(capped["trajectory"], [])
        self.assertEqual(capped["iterate_RN_completed"], 2)
        self.assertEqual(len(capped["next_words"]), 2)
        self.assertEqual(capped["final_RN_completed"], 0)
        self.assertEqual(capped["arithmetic"]["primitive_attempts"], 74)
        self.assertEqual(capped["arithmetic"]["primitives_completed"], 73)
        self.assertEqual(capped["arithmetic"]["primitive_cap_refusals"], 1)
        record("downward_rate_and_failure_prefixes", started,
               dict(downward_rate_word="3fc9999999999999",
                    complete_step_cutoff_primitives=74,
                    capped_attempts=74, capped_completed=73,
                    both_prefixes_retained=True, successful_components_returned=0,
                    original_ceiling_unchanged=G.MAX_OPS))


if __name__ == "__main__":
    unittest.main(verbosity=2)
