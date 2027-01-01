"""Eight finite ordinary methods, all synthetic and source-only until Runtime."""
from fractions import Fraction as F
from time import monotonic_ns
from types import SimpleNamespace
import json
import unittest

from h36_weight_terminal_v1 import (
    prepare_recorded_family, evaluate_point, new_cover, sample_cell, split_cell, prune_cell)
from h36_weight_terminal_v1.binding import read_binding, admit_weights
from h36_weight_terminal_v1.common import Meter, S, T, canonical, sha
from h36_weight_terminal_v1.terminals import terminal_masks
from h36_p256_fixed_family_v1.inherited_work import Work, BudgetStop, OptimizationDeadline
from four_modal_joint_v1 import four_contract as old
from synthetic_inputs import inputs, binding, prepare, work, StopAfterReservation


class TerminalFamilyTests(unittest.TestCase):
    def test_signed_cross_gram_and_single_complete_floor(self):
        w = work()
        family, trace = prepare(w)
        for matrix, den in zip(family.grams, family.denominators):
            self.assertEqual(matrix, ((den//4, -den//4), (-den//4, den//4)))
        m = Meter(w, {}, ("synthetic-mask-checks",))
        middle = terminal_masks(family, (1, 1), 2, m)
        endpoint = terminal_masks(family, (1, 0), 1, m)
        self.assertEqual(tuple(row[2] for row in middle), (0, 0, 0, 0))
        self.assertEqual(tuple(row[2] for row in endpoint),
                         (0, 750_000_000, 1_000_000_000, 1_750_000_000))
        tiny = SimpleNamespace(grams=(((784,),), ((4096,),)),
            denominators=(784 << 298, 16384 << 298))
        one_floor = terminal_masks(tiny, (1,), 1, m)
        self.assertEqual(tuple(row[2] for row in one_floor), (0, 1, 1, 1))
        self.assertTrue(trace["returned"])

    def test_complete_point_uses_actual_wait_and_same_policy(self):
        w = work()
        family, _ = prepare(w)
        trace = {}
        point = evaluate_point(family, (F(1, 2), F(1, 2)),
            expected_family_digest=family.digest, work=w, trace=trace)
        result = json.loads(point.result_record)
        self.assertEqual((result["all_nodes"], result["service_actions"],
                          result["tail_actions"], len(point.complete_policy)),
                         (2478, 7844, 2415, 2478))
        self.assertEqual([(r[0], r[2], r[1], r[3]) for r in point.current_path],
                         [(35, "wait", (0, 2, 2, 0), (0, 2, 2, 0))])
        self.assertEqual(result["final_terminal_ticks"], -old.terminal_loss((0, 2, 2, 0)))
        self.assertEqual(result["raw_upper_units"],
                         min(0, point.tick_value.hi-(-point.cn_upper_units//T)))
        self.assertEqual(result["actual_owner_admission"], None)
        self.assertEqual(len(family.journal.rows), 7)
        self.assertTrue(trace["returned"])

    def test_closed_split_sample_and_stale_version_rejection(self):
        w = work()
        family, _ = prepare(w)
        initial = new_cover(family, expected_family_digest=family.digest, work=w, trace={})
        split = split_cell(initial, 0, 0, F(1, 2), work=w, trace={})
        self.assertEqual(tuple((c.bounds[0], c.upper_units) for c in split.cells),
                         (((F(0), F(1, 2)), 0), ((F(1, 2), F(1)), 0)))
        narrow = split_cell(split, split.cells[0].index, 1, F(1, 4), work=w, trace={})
        empty = next(c for c in narrow.cells if c.status == "empty")
        self.assertEqual(empty.empty_certificate, ("sum_upper_lt_one", 3, 4))
        open_left = next(c for c in narrow.cells if c.index > empty.index)
        sampled = sample_cell(narrow, open_left.index, (F(1, 2), F(1, 2)),
                              work=w, trace={})
        self.assertEqual(len(sampled.points), 1)
        self.assertIs(sampled.points[0].family, family)
        self.assertEqual(json.loads(sampled.record)["upper_units"], 0)
        with self.assertRaisesRegex(ValueError, "OPEN_CELL"):
            sample_cell(sampled, empty.index, (F(1, 2), F(1, 2)), work=w, trace={})
        self.assertEqual(family.journal.point_attempts, 1)
        with self.assertRaisesRegex(ValueError, "CURRENT_IN_MEMORY_COVER_VERSION"):
            split_cell(initial, 0, 0, F(1, 3), work=w, trace={})
        with self.assertRaisesRegex(ValueError, "PROVED_PRUNING_ONLY"):
            prune_cell(sampled, sampled.cells[0].index, work=w, trace={})
        self.assertIs(family.journal.cover_head, sampled)

    def test_paid_zero_epsilon_full_axis_and_width_gates(self):
        raw, members = inputs()
        w = work()
        def check(paid, epsilon, weights):
            b = binding(members, paid, epsilon)
            admitted, _ = read_binding(b, sha(b), members)
            meter = Meter(w, {}, (b, weights))
            return meter.step("weights", 512, lambda: admit_weights(admitted, weights, meter))
        self.assertEqual(check((True, False), F(0), (F(1), F(0))), ((1, 0), 1))
        self.assertEqual(check((True, True), F(0), (F(1), F(0))), ((1, 0), 1))
        with self.assertRaisesRegex(ValueError, "UNPAID_COORDINATE"):
            check((True, False), F(0), (F(1, 2), F(1, 2)))
        self.assertEqual(check((True, True), F(1, 2), (F(1, 2), F(1, 2))), ((1, 1), 2))
        with self.assertRaisesRegex(ValueError, "PAID_EPSILON"):
            check((True, True), F(1, 2), (F(1), F(0)))
        with self.assertRaisesRegex(ValueError, "EXACT_FRACTION_WEIGHT"):
            check((True, True), F(0), (True, F(0)))
        with self.assertRaisesRegex(ValueError, "COMMON_WEIGHT_DENOMINATOR"):
            check((True, True), F(0), (F(1, (1 << 127)-1), F(1, (1 << 127)-3)))
        trace = {}
        with self.assertRaisesRegex(ValueError, "LOCAL_FAMILY_AND_WORK"):
            evaluate_point({"prepared": True}, (F(1),), expected_family_digest="0"*64,
                           work=w, trace=trace)
        self.assertFalse(trace["returned"])

    def test_bank_identity_and_nonfinite_failures_keep_prefix(self):
        raw, members = inputs()
        wrong = json.loads(members[1])
        wrong["records"]["image"]["target_tree_digest"] = "0"*64
        changed = (members[0], canonical(wrong))
        b = binding(changed)
        trace = {}
        with self.assertRaisesRegex(ValueError, "EXACT_SHARED_TARGET"):
            prepare_recorded_family(b, changed, expected_binding_sha256=sha(b),
                                     work=work(), trace=trace)
        self.assertEqual(len(trace["checked_members"]), 2)
        self.assertEqual(len(trace["journal"].rows), 3)
        invalid = json.loads(members[1])
        field = invalid["records"]["image"]["output_f32_le"]
        invalid["records"]["image"]["output_f32_le"] = "0000c07f"+field[8:]
        changed = (members[0], canonical(invalid))
        b = binding(changed)
        trace = {}
        with self.assertRaisesRegex(ValueError, "NONFINITE_F32"):
            prepare_recorded_family(b, changed, expected_binding_sha256=sha(b),
                                     work=work(), trace=trace)
        self.assertEqual(len(trace["checked_members"]), 1)
        self.assertEqual(len(trace["journal"].rows), 2)
        self.assertIs(trace["primary"], trace["member_traces"][1]["primary"])

    def test_entry_budget_fails_before_bank_preparation(self):
        raw, members = inputs()
        w = Work(98_303, monotonic_ns()+300_000_000_000)
        trace = {}
        with self.assertRaises(BudgetStop):
            prepare_recorded_family(raw, members, expected_binding_sha256=sha(raw),
                                     work=w, trace=trace)
        self.assertEqual((w.units, w.attempted_units), (0, 98_304))
        self.assertFalse(trace["returned"])
        self.assertIsInstance(trace["primary"], BudgetStop)

    def test_late_point_check_retains_complete_local_return(self):
        w = StopAfterReservation()
        family, _ = prepare(w)
        w.stop_kind = "h36_weight.point_return"
        trace = {}
        with self.assertRaises(OptimizationDeadline):
            evaluate_point(family, (F(1, 2), F(1, 2)),
                expected_family_digest=family.digest, work=w, trace=trace)
        self.assertFalse(trace["returned"])
        self.assertIsNotNone(trace["provisional"])
        self.assertTrue(trace["last_operation"]["returned"])
        self.assertEqual(len(family.journal.rows), 7)
        self.assertEqual(len(trace["provisional"].complete_policy), 2478)
        self.assertIsInstance(trace["primary"], OptimizationDeadline)

    def test_late_cover_check_keeps_parent_and_all_children(self):
        w = StopAfterReservation()
        family, _ = prepare(w)
        initial = new_cover(family, expected_family_digest=family.digest, work=w, trace={})
        w.stop_kind = "h36_weight.cover_return"
        trace = {}
        with self.assertRaises(OptimizationDeadline):
            split_cell(initial, 0, 0, F(1, 2), work=w, trace=trace)
        self.assertIs(family.journal.cover_head, initial)
        self.assertFalse(trace["returned"])
        self.assertEqual(len(trace["provisional_children"]), 2)
        self.assertEqual(len(trace["provisional"].cells), 2)
        self.assertEqual(family.journal.rows[-1]["name"], "cover.2.json")
