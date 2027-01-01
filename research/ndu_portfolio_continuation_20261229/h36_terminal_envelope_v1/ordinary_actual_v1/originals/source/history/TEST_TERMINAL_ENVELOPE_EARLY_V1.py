"""Eight original-style ordinary methods; one table and two complete graph scans."""
from fractions import Fraction as F
import json
import unittest

from h36_p256_fixed_family_v1.inherited_work import Work, BudgetStop, OptimizationDeadline
from h36_p256_fixed_family_v1.numerics import _counters
from h36_weight_terminal_v1.common import Meter, S, T
from h36_weight_terminal_v1.contract import PointEvidence
from h36_weight_table_v1 import prepare_shared_table
from h36_terminal_envelope_v1 import solve_joint
from h36_terminal_envelope_v1.contract import Q, EnvelopeEvidence, JointEvidence
from h36_terminal_envelope_v1.binding import bind_path
from h36_terminal_envelope_v1.selector import _quadratic
from synthetic_inputs import StopAfterReservation
from word_metadata import fee_pairs, numeric_rows, original
from envelope_inputs import prepare_distinct_masks, emit, emit_setup, _failure


class TerminalEnvelopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = StopAfterReservation()
        cls.family, cls.session, cls.result = None, None, None
        cls.family_trace, cls.shared_trace, cls.joint_trace = {}, {}, {}
        cls.output_bytes, cls.output_pending = 0, None
        cls.library_at_start = _counters()
        try:
            cls.family = prepare_distinct_masks(cls.work, cls.family_trace)
            cls.session = prepare_shared_table(cls.family,
                expected_family_digest=cls.family.digest, work=cls.work, trace=cls.shared_trace)
            cls.result = solve_joint(cls.session,
                expected_session_digest=cls.session.digest, work=cls.work, trace=cls.joint_trace)
            cls.library_after_setup = _counters()
        finally:
            emit_setup(cls)

    @classmethod
    def tearDownClass(cls):
        late = getattr(cls, "late_trace", {})
        emit(cls, "ENVELOPE_ORDINARY_FINAL", dict(
            schema="hepta.h36-terminal-envelope-ordinary-final.v1",
            work=cls.work.snapshot(), library_after=_counters(),
            point_attempts=cls.family.journal.point_attempts,
            cover_events=cls.family.journal.cover_events,
            original_count=len(cls.family.journal.rows), original_bytes=cls.family.journal.total,
            scalar_attempts=len(getattr(cls, "scalar_records", [])),
            scalar_returns=sum(r["returned"] for r in getattr(cls, "scalar_records", [])),
            preflight_refusals=getattr(cls, "preflight_records", []),
            late_returned=late.get("last_operation", {}).get("returned"),
            late_path_prefix=late.get("same_weight_path_binding"),
            late_primary=_failure(late.get("primary")),
            full_graph_journal_delivered=False, models=0, owners=0), 32768)

    def test_01_exact_four_mask_selector_and_full_weight_denominator(self):
        out = self.result
        choice = out.envelope.selection.choices
        self.assertEqual(tuple(c.k for c in choice),
                         (Q//2, Q//2, (Q+1)//3, (3*Q+1)//7))
        self.assertEqual(out.envelope.terminal_mask, 3)
        self.assertEqual(out.weights, (F((3*Q+1)//7, Q), F(Q-(3*Q+1)//7, Q)))
        self.assertEqual(out.point.common_denominator, Q)
        self.assertEqual(tuple(out.point.integer_weights),
                         ((3*Q+1)//7, Q-(3*Q+1)//7))
        saved = json.loads(out.envelope.selection.raw)
        self.assertEqual(saved["q"], Q)
        self.assertEqual(saved["admissible_grid"], [0, Q])
        for row, selected in zip(saved["rows"], choice):
            self.assertEqual(row["selected_k"], selected.k)
            self.assertTrue(row["ratio_checked"])
            self.assertEqual(row["original_all_masks"][selected.mask],
                             list(out.envelope.selection.masks[selected.mask]))
            self.assertIn(selected.k, [x["k"] for x in row["candidates"]])
            self.assertEqual(min(x["value"] for x in row["candidates"]),
                             row["selected_value"])
        self.assertEqual(saved["execution_permission"], "DENY_ALL")

    def test_02_one_table_two_nominal_scans_and_different_off_path_terminals(self):
        out, log = self.result, self.family.journal
        build = self.shared_trace["table_trace"]["grid_build"]
        self.assertEqual((build["solve_attempts"], build["solve_returns"],
                          len(build["calls"])), (33, 33, 33))
        self.assertTrue(all(r["raw"] and r["primary"] is None and r["outer_completed"]
                            for r in build["calls"]))
        self.assertEqual(dict(self.session.construction_delta)["tree.solves"], 33)
        self.assertEqual(self.library_after_setup["tree.solves"]
                         -self.library_at_start["tree.solves"], 33)
        self.assertIs(type(out), JointEvidence)
        self.assertIs(type(out.envelope), EnvelopeEvidence)
        self.assertIs(type(out.point), PointEvidence)
        self.assertIs(out.envelope.session, self.session)
        self.assertIs(out.point.family, self.family)
        self.assertIs(self.session.work, self.work)
        self.assertEqual((log.point_attempts, log.cover_events, len(log.rows)), (2, 0, 27))
        self.assertEqual(self.session.work_binding,
                         (self.work.limit, self.work.deadline_ns, self.work.started_ns))
        nodes = self.joint_trace["point_trace"]["compiled_nodes"]
        self.assertEqual(len(out.envelope.complete_policy), 2478)
        self.assertEqual(len(out.point.complete_policy), 2478)
        self.assertTrue(all(e.terminal_ticks >= p.terminal_ticks
                            for e, p in zip(out.envelope.nodes, nodes)))
        for progress in ((0, 2, 0, 0), (0, 0, 2, 0)):
            index = self.family.ids[progress]
            self.assertNotEqual(out.envelope.nodes[index].terminal_ticks,
                                nodes[index].terminal_ticks)
        for name in ("envelope_trace", "point_trace"):
            trace = self.joint_trace[name]
            self.assertTrue(trace["returned"])
            self.assertEqual(trace["library_before"], trace["library_after"])
        with self.assertRaises(TypeError):
            EnvelopeEvidence()
        with self.assertRaises(TypeError):
            JointEvidence()

    def test_03_actual_tail_same_complete_path_and_outward_joint_gap(self):
        out, env, point = self.result, self.result.envelope, self.result.point
        relation = self.joint_trace["completed_path_binding"]
        expected = [(35, "wait", (0, 2, 2, 0), (0, 2, 2, 0))]
        for path in (env.current_path, point.current_path):
            self.assertEqual([(r[0], r[2], r[1], r[3]) for r in path], expected)
        self.assertTrue(relation["raw_terminal_equal"])
        self.assertTrue(relation["complete_fees_equal"])
        self.assertEqual((relation["mask"], relation["slots"]), (3, 1))
        self.assertEqual(env.cn_upper_units, point.cn_upper_units)
        self.assertEqual(env.terminal_correction, -(-env.cn_upper_units//T))
        self.assertEqual(env.grid_correction, -(-7*env.cn_upper_units//(5*Q)))
        self.assertEqual(out.lower_units, point.tick_value.lo)
        self.assertEqual(out.upper_units,
                         min(0, env.tick_value.hi+env.terminal_correction+env.grid_correction))
        self.assertEqual(out.gap_units, out.upper_units-out.lower_units)
        self.assertEqual(out.width_bound_units,
            env.tick_value.hi-env.tick_value.lo+point.tick_value.hi-point.tick_value.lo
            +env.terminal_correction+env.grid_correction)
        self.assertLessEqual(0, out.gap_units)
        self.assertLessEqual(out.gap_units, out.width_bound_units)
        self.assertLess(1000*out.width_bound_units, 2*S)
        record = json.loads(out.record)
        self.assertEqual(record["denominator_bits"], 256)
        self.assertIsNone(record["true_policy_regret"])
        self.assertIsNone(record["actual_owner_admission"])
        self.assertEqual(record["execution_permission"], "DENY_ALL")
        for evidence in (env, point):
            saved = json.loads(evidence.result_record)
            tail = saved["current_tail_action"]
            self.assertEqual((tail[0], tail[1], tail[7], tail[8]), ("TAIL", None, None, 1))
            self.assertEqual(tail[6], saved["tick_value"])

    def test_04_complete_signed_words_queries_and_original_power_tables(self):
        fees = fee_pairs(self.session.fee_raw, self.family.nodes)
        self.assertEqual(len(fees), 10322)
        for number, name in ((1, "envelope_trace"), (2, "point_trace")):
            trace = self.joint_trace[name]
            nodes = (self.result.envelope.nodes if number == 1
                     else tuple(trace["compiled_nodes"]))
            local = trace["numeric_trace"]
            values = local["numeric_provisional"]
            prefix = "point."+str(number)+"."
            raw = original(self.family.journal, prefix+"numeric.bin")
            rows = numeric_rows(raw, self.family.nodes, fees)
            for node, value, row in zip(nodes, values, rows):
                self.assertEqual((row["node"], row["value"], row["terminal"]),
                    (value.index, (value.value.lo, value.value.hi),
                     (node.terminal.lo, node.terminal.hi)))
                self.assertEqual((row["selected"], row["policy_raw"], row["policy_version"]),
                                 (value.selected, value.policy_raw, value.policy_version))
                expected = tuple((a.label, a.child, a.fee_ticks, (a.fee.lo, a.fee.hi),
                    (a.raw_lower.lo, a.raw_lower.hi), (a.raw_upper.lo, a.raw_upper.hi),
                    (a.value.lo, a.value.hi), a.child_version, a.wait_slots)
                    for a in value.actions)
                self.assertEqual(row["actions"], expected)
            with self.assertRaisesRegex(AssertionError, "short numeric words"):
                numeric_rows(raw[:-1], self.family.nodes, fees)
            query = original(self.family.journal, prefix+"query_bounds.bin")
            index = json.loads(original(self.family.journal, prefix+"query_index.json"))
            self.assertEqual((index["pair_count"], local["query_attempts"],
                              local["query_returns"], len(query)), (45813, 45813, 45813, 66*45813))
            for offset, pair in enumerate(local["query_values"]):
                start = 66*offset
                self.assertEqual((int.from_bytes(query[start:start+33], "big", signed=True),
                    int.from_bytes(query[start+33:start+66], "big", signed=True)),
                    (pair.lo, pair.hi))
            cursor = 0
            for kind, node, slot, first, services, waits in index["rows"]:
                self.assertEqual(first, cursor)
                cursor += services+waits
            self.assertEqual(cursor, 45813)
            self.assertEqual(index["rows"][-1],
                [1, self.family.ids[(0, 2, 2, 0)], 35, 45812, 0, 1])
            tables = json.loads(original(self.family.journal, prefix+"tables.json"))
            for field in ("a_minus", "a_plus", "q_minus", "q_plus"):
                pair = getattr(local["tables"], field)
                self.assertEqual(tables[field], [pair.lo, pair.hi])
            for field in ("minus", "plus"):
                expected = [[i, p.lo, p.hi, s.lo, s.hi]
                            for i, (p, s) in enumerate(getattr(local["tables"], field))]
                self.assertEqual(tables[field], expected)
        wrapper = json.loads(self.result.envelope.numeric_record)
        self.assertFalse(wrapper["fixed_weight_node_values"])
        self.assertEqual(wrapper["envelope_digest"], self.result.envelope.scope_digest)
        self.assertEqual(_counters(), self.library_after_setup)

    def test_05_seven_bounded_selector_faces_tie_and_real_rejections(self):
        zero = ((0, 0), (0, 0))
        cases = (
            ("flat", zero, 1, 0, Q, Q//2, None),
            ("left", ((1, 0), (0, 0)), 1, Q//4, 3*Q//4, Q//4, None),
            ("right", ((0, 0), (0, 1)), 1, Q//4, 3*Q//4, 3*Q//4, None),
            ("tie", ((2*Q-1, 0), (0, 1)), 2*Q, 0, Q, 0, None),
            ("singleton", ((1, 0), (0, 0)), 1, Q//2, Q//2, Q//2, None),
            ("negative_a", ((0, 1), (1, 0)), 1, 0, Q, None, "ORIGINAL_CONVEX_QUADRATIC"),
            ("flat_nonzero_b", ((2, 1), (1, 0)), 1, 0, Q, None,
             "FLAT_PSD_QUADRATIC_HAS_ZERO_LINEAR_TERM"))
        records, trace = [], {}
        self.__class__.scalar_records, self.__class__.scalar_trace = records, trace
        meter = Meter(self.work, trace, cases)
        try:
            for name, gram, den, lower, upper, expected, rejection in cases:
                pending = {}
                row = dict(name=name, grams=(gram, zero), denominators=(den, 1),
                    lower=lower, upper=upper, pending=pending, returned=False,
                    value=None, failure=None)
                records.append(row)
                try:
                    value = meter.step("quadratic", 2048, lambda:
                        _quadratic(1, (gram, zero), (den, 1), lower, upper, pending))
                    row["value"], row["returned"] = value, True
                except ValueError as error:
                    meter.failed(error)
                    row["failure"] = _failure(error)
                    if rejection is None:
                        raise
                    self.assertEqual(str(error), rejection)
                else:
                    self.assertIsNone(rejection)
                    self.assertEqual(value[0], expected)
            self.assertEqual((len(records), sum(r["returned"] for r in records)), (7, 5))
            self.assertEqual(records[3]["pending"]["candidates"][0]["value"],
                             records[3]["pending"]["candidates"][1]["value"])
            self.assertEqual(len(trace["secondary"]), 1)
        finally:
            emit(self.__class__, "ENVELOPE_SELECTOR_ORDINARY", records, 32768)
        self.assertEqual(_counters(), self.library_after_setup)

    def test_06_public_preflight_refusals_never_repeat_either_graph(self):
        saved = self.family.journal.snapshot()
        wrong = ("0" if self.session.digest[0] != "0" else "1")+self.session.digest[1:]
        cases = ((self.session, self.session.digest, "ONE_JOINT_ENVELOPE_ATTEMPT"),
                 (self.session, wrong, "EXPECTED_SHARED_TABLE_SESSION"),
                 ({}, self.session.digest, "LOCAL_SHARED_TABLE_SESSION"))
        rows = []
        self.__class__.preflight_records = rows
        for session, expected, message in cases:
            trace, before = {}, self.work.units
            with self.assertRaisesRegex(ValueError, message):
                solve_joint(session, expected_session_digest=expected, work=self.work, trace=trace)
            rows.append(dict(error=message, charge=self.work.units-before,
                             returned=trace["returned"], primary=_failure(trace["primary"])))
            self.assertEqual(self.work.units-before, 102400)
            self.assertFalse(trace["returned"])
            self.assertIsInstance(trace["primary"], ValueError)
        self.assertEqual(self.family.journal.snapshot(), saved)
        self.assertEqual(self.family.journal.point_attempts, 2)
        self.assertEqual(_counters(), self.library_after_setup)

    def test_07_zero_budget_is_charged_attempt_and_no_joint_return(self):
        zero = Work(0, self.work.deadline_ns)
        trace = {}
        with self.assertRaises(BudgetStop):
            solve_joint(self.session, expected_session_digest=self.session.digest,
                        work=zero, trace=trace)
        self.assertEqual((zero.units, zero.attempted_units), (0, 98304))
        self.assertFalse(trace["returned"])
        self.assertIsInstance(trace["primary"], BudgetStop)
        self.assertEqual(self.family.journal.point_attempts, 2)
        self.assertEqual(_counters(), self.library_after_setup)

    def test_08_late_path_check_preserves_real_complete_local_return(self):
        trace = {}
        meter = Meter(self.work, trace, (self.result.envelope, self.result.point))
        self.__class__.late_trace = trace
        saved = self.family.journal.snapshot()
        self.work.stop_kind = "h36_weight.path_slot"
        caught = None
        try:
            bind_path(self.result.envelope, self.result.point,
                      self.joint_trace["point_trace"], self.session, meter)
        except OptimizationDeadline as error:
            caught = error
            meter.failed(error)
        self.assertIsNotNone(caught)
        self.assertIs(trace["primary"], caught)
        self.assertFalse(trace["returned"])
        self.assertTrue(trace["last_operation"]["returned"])
        self.assertEqual(tuple(trace["same_weight_path_binding"]), self.result.envelope.current_path)
        self.assertEqual(trace["last_operation"]["value"], self.result.envelope.current_path[0])
        self.assertTrue(self.work.expired)
        self.assertEqual(self.family.journal.snapshot(), saved)
        self.assertEqual(self.family.journal.point_attempts, 2)
        self.assertLessEqual(self.work.units, 88218097)
        self.assertEqual(_counters(), self.library_after_setup)
