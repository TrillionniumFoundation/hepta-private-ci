"""Eight ordinary methods, two complete points and one paid shared N32 table."""
from fractions import Fraction as F
from time import monotonic_ns
import json
import unittest

from h36_weight_terminal_v1.common import Meter, S, T
from h36_weight_terminal_v1.contract import PointEvidence
from h36_weight_terminal_v1 import point_binding as old_point, cover_state as old_cover
from h36_p256_fixed_family_v1.inherited_work import Work, BudgetStop, OptimizationDeadline
from h36_p256_fixed_family_v1.numerics import _counters
from h36_weight_table_v1 import (
    prepare_shared_table, evaluate_point, new_cover, sample_cell)
from h36_weight_table_v1.contract import require_session
from h36_weight_table_v1.compact import numeric_words
from synthetic_inputs import prepare, StopAfterReservation
from word_metadata import fee_pairs, numeric_rows, original, emit_fixture


class SharedWeightTableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = StopAfterReservation()
        cls.session, cls.states, cls.point_traces = None, [], []
        cls.shared_trace, cls.family_trace = {}, None
        cls.library_at_start = _counters()
        try:
            cls.family, cls.family_trace = prepare(cls.work)
            cls.session = prepare_shared_table(cls.family,
                expected_family_digest=cls.family.digest, work=cls.work, trace=cls.shared_trace)
            state = new_cover(cls.family, expected_family_digest=cls.family.digest,
                              work=cls.work, trace={})
            cls.states.append(state)
            for weights in ((F(1, 2), F(1, 2)), (F(1), F(0))):
                local = {}
                cls.point_traces.append(local)
                state = sample_cell(cls.session, state, 0, weights, work=cls.work, trace=local)
                cls.states.append(state)
            cls.library_after_setup = _counters()
        finally:
            emit_fixture(cls.shared_trace.get("table_trace", {}), cls.session,
                         cls.states, cls.work)

    @classmethod
    def tearDownClass(cls):
        partial = getattr(cls, "late_trace", {}).get("compact_pending")
        summary = dict(schema="hepta.shared-table-ordinary-final.v1",
            work=cls.work.snapshot(), library_after=_counters(),
            point_attempts=cls.family.journal.point_attempts,
            cover_events=cls.family.journal.cover_events,
            original_count=len(cls.family.journal.rows),
            original_bytes=cls.family.journal.total,
            late_prefix_bytes=None if partial is None else partial["valid_bytes"],
            late_raw_complete=None if partial is None else
                partial["raw"] is not None and len(partial["raw"]) == partial["expected_bytes"],
            full_point_journal_delivered=False)
        print("SHARED_TABLE_ORDINARY_FINAL "+json.dumps(
            summary, sort_keys=True, separators=(",", ":")), flush=True)

    def test_01_one_paid_construction_and_cumulative_counters(self):
        trace = self.shared_trace["table_trace"]["grid_build"]
        self.assertEqual((trace["solve_attempts"], trace["solve_returns"], len(trace["calls"])),
                         (33, 33, 33))
        self.assertEqual(dict(self.session.construction_delta)["tree.solves"], 33)
        self.assertEqual(self.library_after_setup["tree.solves"]
                         -self.library_at_start["tree.solves"], 33)
        self.assertTrue(all(r["raw"] and r["primary"] is None and r["outer_completed"]
                            for r in trace["calls"]))
        self.assertIs(self.session.work, self.work)
        self.assertEqual(len(self.family.journal.rows), 26)
        self.assertEqual((self.family.journal.point_attempts,
                          self.family.journal.cover_events), (2, 3))
        for local in self.point_traces:
            point = local["point_trace"]
            self.assertEqual(point["library_before"], point["library_after"])
            self.assertTrue(point["returned"])
        self.assertEqual(self.session.work_binding,
                         (self.work.limit, self.work.deadline_ns, self.work.started_ns))

    def test_02_same_family_two_weights_and_actual_tail(self):
        points = self.states[-1].points
        self.assertEqual(tuple(p.weights for p in points),
                         ((F(1, 2), F(1, 2)), (F(1), F(0))))
        for point, outer in zip(points, self.point_traces):
            self.assertIs(type(point), PointEvidence)
            self.assertIs(point.family, self.family)
            self.assertEqual(len(point.complete_policy), 2478)
            self.assertEqual([(r[0], r[2], r[1], r[3]) for r in point.current_path],
                             [(35, "wait", (0, 2, 2, 0), (0, 2, 2, 0))])
            result = json.loads(point.result_record)
            tail = result["current_tail_action"]
            self.assertEqual((tail[0], tail[1], tail[7], tail[8]), ("TAIL", None, None, 1))
            self.assertEqual(tail[6], result["tick_value"])
            self.assertEqual(result["original_h1_calls_this_point"], 0)
            self.assertEqual(set(result["observed_numeric_delta"].values()), {0})
            self.assertEqual(point.raw_upper_units,
                             min(0, point.tick_value.hi-(-point.cn_upper_units//T)))
            self.assertLess(1000*(point.raw_upper_units-point.tick_value.lo), S)
            self.assertEqual(result["actual_owner_admission"], None)
            self.assertEqual(result["true_policy_regret"], None)
        ticks0 = json.loads(points[0].terminal_record)["ordered_terminal_ticks"]
        ticks1 = json.loads(points[1].terminal_record)["ordered_terminal_ticks"]
        self.assertNotEqual(ticks0, ticks1)
        self.assertLessEqual(points[1].tick_value.hi, points[0].tick_value.hi)

    def test_03_lossless_original_signed_fields_and_policy_bytes(self):
        fees = fee_pairs(self.session.fee_raw, self.family.nodes)
        self.assertEqual(len(fees), 10322)
        for number, outer in enumerate(self.point_traces, 1):
            local = outer["point_trace"]
            nodes = tuple(local["compiled_nodes"])
            values = local["numeric_trace"]["numeric_provisional"]
            raw = original(self.family.journal, "point."+str(number)+".numeric.bin")
            decoded = numeric_rows(raw, self.family.nodes, fees)
            for node, value, row in zip(nodes, values, decoded):
                self.assertEqual(row["node"], value.index)
                self.assertEqual(row["value"], (value.value.lo, value.value.hi))
                self.assertEqual(row["terminal"], (node.terminal.lo, node.terminal.hi))
                self.assertEqual((row["selected"], row["policy_raw"], row["policy_version"]),
                                 (value.selected, value.policy_raw, value.policy_version))
                self.assertEqual(row["wait_fee"], (node.wait_fee.lo, node.wait_fee.hi))
                expected = tuple((a.label, a.child, a.fee_ticks, (a.fee.lo, a.fee.hi),
                    (a.raw_lower.lo, a.raw_lower.hi), (a.raw_upper.lo, a.raw_upper.hi),
                    (a.value.lo, a.value.hi), a.child_version, a.wait_slots)
                    for a in value.actions)
                self.assertEqual(row["actions"], expected)
            with self.assertRaisesRegex(AssertionError, "short numeric words"):
                numeric_rows(raw[:-1], self.family.nodes, fees)
        self.assertEqual(_counters(), self.library_after_setup)

    def test_04_all_queries_complete_axis_and_original_tables(self):
        for number, outer in enumerate(self.point_traces, 1):
            local = outer["point_trace"]["numeric_trace"]
            prefix = "point."+str(number)+"."
            raw = original(self.family.journal, prefix+"query_bounds.bin")
            index = json.loads(original(self.family.journal, prefix+"query_index.json"))
            self.assertEqual((index["pair_count"], local["query_attempts"],
                              local["query_returns"]), (45813, 45813, 45813))
            self.assertEqual(len(raw), 66*45813)
            for offset, value in enumerate(local["query_values"]):
                start = 66*offset
                actual = (int.from_bytes(raw[start:start+33], "big", signed=True),
                          int.from_bytes(raw[start+33:start+66], "big", signed=True))
                self.assertEqual(actual, (value.lo, value.hi))
            cursor = 0
            for kind, node, slot, first, services, waits in index["rows"]:
                self.assertEqual(first, cursor)
                cursor += services+waits
            self.assertEqual(cursor, 45813)
            self.assertEqual(index["rows"][-1],
                [1, self.family.ids[(0, 2, 2, 0)], 35, 45812, 0, 1])
            tables = json.loads(original(self.family.journal, prefix+"tables.json"))
            for name in ("a_minus", "a_plus", "q_minus", "q_plus"):
                pair = getattr(local["tables"], name)
                self.assertEqual(tables[name], [pair.lo, pair.hi])
            for name in ("minus", "plus"):
                expected = [[i, p.lo, p.hi, s.lo, s.hi]
                            for i, (p, s) in enumerate(getattr(local["tables"], name))]
                self.assertEqual(tables[name], expected)

    def test_05_reject_reconstruction_wrong_version_and_unpriced_points(self):
        log, count = self.family.journal, len(self.family.journal.rows)
        with self.assertRaisesRegex(ValueError, "ONE_TABLE_CONSTRUCTION_PER_FAMILY"):
            prepare_shared_table(self.family, expected_family_digest=self.family.digest,
                                 work=self.work, trace={})
        with self.assertRaisesRegex(ValueError, "EXPECTED_SHARED_TABLE_SESSION"):
            evaluate_point(self.session, (F(1), F(0)), expected_session_digest="0"*64,
                           work=self.work, trace={})
        with self.assertRaisesRegex(ValueError, "LOCAL_SHARED_TABLE_SESSION"):
            require_session({}, self.work)
        with self.assertRaisesRegex(ValueError, "LOCAL_FAMILY_AND_WORK"):
            require_session(self.session, object())
        with self.assertRaisesRegex(ValueError, "NORMALIZED_FULL_WEIGHTS"):
            evaluate_point(self.session, (F(1), F(1)),
                expected_session_digest=self.session.digest, work=self.work, trace={})
        with self.assertRaisesRegex(ValueError, "EXACT_FRACTION_WEIGHT"):
            evaluate_point(self.session, (True, F(0)),
                expected_session_digest=self.session.digest, work=self.work, trace={})
        with self.assertRaisesRegex(ValueError, "POINT_ATTEMPT_CAP"):
            evaluate_point(self.session, (F(1), F(0)),
                expected_session_digest=self.session.digest, work=self.work, trace={})
        self.assertEqual((log.point_attempts, len(log.rows)), (4, count))
        self.assertEqual(_counters(), self.library_after_setup)

    def test_06_old_cover_head_default_and_failed_pruning(self):
        with self.assertRaisesRegex(ValueError, "CURRENT_IN_MEMORY_COVER_VERSION"):
            sample_cell(self.session, self.states[0], 0, (F(1, 2), F(1, 2)),
                        work=self.work, trace={})
        with self.assertRaisesRegex(ValueError, "PROVED_PRUNING_ONLY"):
            old_cover.prune_cell(self.states[-1], 0, work=self.work, trace={})
        self.assertIs(self.family.journal.cover_head, self.states[-1])
        self.assertIs(old_cover.evaluate_point, old_point.evaluate_point)
        self.assertIsNot(evaluate_point, old_point.evaluate_point)
        self.assertEqual(self.family.journal.point_attempts, 4)

    def test_07_zero_budget_fails_before_any_shared_call(self):
        zero = Work(0, self.work.deadline_ns)
        trace = {}
        with self.assertRaises(BudgetStop):
            prepare_shared_table(self.family, expected_family_digest=self.family.digest,
                                 work=zero, trace=trace)
        self.assertEqual((zero.units, zero.attempted_units), (0, 98304))
        self.assertFalse(trace["returned"])
        self.assertIsInstance(trace["primary"], BudgetStop)
        self.assertEqual(_counters(), self.library_after_setup)

    def test_08_late_encoding_keeps_all_actual_word_bytes(self):
        local = self.point_traces[1]["point_trace"]
        nodes = tuple(local["compiled_nodes"])
        values = local["numeric_trace"]["numeric_provisional"]
        expected = original(self.family.journal, "point.2.numeric.bin")
        trace = {}
        meter = Meter(self.work, trace, (nodes, values))
        self.__class__.late_trace = trace
        rows_before = len(self.family.journal.rows)
        self.work.stop_kind = "h36_weight.record_encode"
        caught = None
        try:
            numeric_words(nodes, values, self.family.nodes, meter)
        except OptimizationDeadline as error:
            caught = error
            meter.failed(error)
        self.assertIsNotNone(caught)
        self.assertIs(trace["primary"], caught)
        self.assertFalse(trace["returned"])
        self.assertTrue(trace["last_operation"]["returned"])
        self.assertEqual(trace["compact_pending"]["valid_bytes"], len(expected))
        self.assertEqual(trace["compact_pending"]["raw"], expected)
        self.assertTrue(self.work.expired)
        self.assertEqual(len(self.family.journal.rows), rows_before)
        self.assertIs(self.family.journal.cover_head, self.states[-1])
        self.assertEqual(_counters(), self.library_after_setup)
