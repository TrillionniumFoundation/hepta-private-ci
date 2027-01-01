"""Six bounded ordinary methods; one synthetic full graph, zero actual banks."""
from dataclasses import replace
from fractions import Fraction as F
import json
import unittest

from h36_p256_fixed_family_v1.inherited_work import Work, BudgetStop, OptimizationDeadline
from h36_p256_fixed_family_v1.numerics import _counters
from h36_weight_terminal_v1.common import Meter, S, T
from h36_weight_table_v1 import prepare_shared_table
from h36_bank_attained_v1 import (
    solve_attained, renderer_arguments, require_live_owner_admission, LiveCompositionDenied)
from h36_bank_attained_v1.path_binding import bind_attained_path
from h36_bank_attained_v1.types import Q, AttainedPathEvidence, BankFamily, BankTableSession
from h36_bank_attained_v1.budget import admit_budget, WHOLE_FIXED
from synthetic_inputs import StopAfterReservation
from envelope_inputs import prepare_distinct_masks
from word_metadata import fee_pairs, numeric_rows, original
from attained_ordinary_support import emit, failure, preserve_setup_output


class BankAttainedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = StopAfterReservation()
        cls.family = cls.session = cls.result = None
        cls.family_trace, cls.shared_trace, cls.attained_trace = {}, {}, {}
        cls.output_bytes, cls.output_pending, cls.output_failure = 0, None, None
        cls.refusals, cls.unit_records = [], []
        cls.library_before = _counters()
        primary = None
        try:
            cls.family = prepare_distinct_masks(cls.work, cls.family_trace)
            cls.session = prepare_shared_table(cls.family,
                expected_family_digest=cls.family.digest, work=cls.work, trace=cls.shared_trace)
            cls.result = solve_attained(cls.session,
                expected_session_digest=cls.session.digest, work=cls.work, trace=cls.attained_trace)
            cls.library_after = _counters()
        except BaseException as error:
            primary = error
            raise
        finally:
            preserve_setup_output(cls, primary)

    @classmethod
    def tearDownClass(cls):
        late = getattr(cls, "late_trace", {})
        emit(cls, "ATTAINED_ORDINARY_FINAL", dict(
            evidence_kind="SYNTHETIC_ORDINARY", work=cls.work.snapshot(),
            library_after=_counters(), refusals=cls.refusals, unit_records=cls.unit_records,
            late_primary=failure(late.get("primary")),
            late_local_return=late.get("last_operation", {}).get("returned"),
            late_rows=late.get("attained_path_binding", {}).get("rows"),
            journal_rows=len(cls.family.journal.rows), journal_bytes=cls.family.journal.total,
            point_attempts=cls.family.journal.point_attempts,
            actual_bank_calls=0, owner_calls=0, model_calls=0, renderer_calls=0,
            full_graph_journal_delivered=False, lifetime_complete=False), 32768)

    def test_01_attained_exact_grid_weight_and_real_tail(self):
        out, env = self.result, self.result.envelope
        self.assertIs(type(out), AttainedPathEvidence)
        self.assertEqual(tuple(c.k for c in env.selection.choices),
                         (Q//2, Q//2, (Q+1)//3, (3*Q+1)//7))
        k = (3*Q+1)//7
        self.assertEqual(out.weights, (F(k, Q), F(Q-k, Q)))
        self.assertEqual(out.renderer_numerator0, k)
        self.assertEqual(out.fixed_path, env.current_path)
        self.assertEqual([(r[0], r[2], r[1], r[3]) for r in out.fixed_path],
                         [(35, "wait", (0, 2, 2, 0), (0, 2, 2, 0))])
        self.assertIsNone(out.path_interval)
        self.assertEqual(out.lower_units, env.tick_value.lo)
        self.assertEqual(out.upper_units,
            min(0, env.tick_value.hi+env.terminal_correction+env.grid_correction))
        self.assertEqual(out.gap_units, out.upper_units-out.lower_units)
        self.assertEqual(env.terminal_correction, -(-env.cn_upper_units//T))
        self.assertEqual(env.grid_correction, -(-7*env.cn_upper_units//(5*Q)))
        row = json.loads(out.record)
        self.assertEqual((row["fixed_weight_full_graph_calls"], row["extra_path_inverse_calls"],
                          row["extra_path_table_queries"], row["extra_path_p256_rational_calls"]),
                         (0, 0, 0, 1))
        self.assertIsNone(row["actual_owner_admission"])
        self.assertFalse(row["acquisition_prefix_charged_in_objective"])

    def test_02_one_complete_graph_and_unchanged_original_words(self):
        env, log = self.result.envelope, self.family.journal
        build = self.shared_trace["table_trace"]["grid_build"]
        self.assertEqual((build["solve_attempts"], build["solve_returns"]), (33, 33))
        self.assertEqual(self.library_after["tree.solves"]-self.library_before["tree.solves"], 33)
        self.assertEqual((log.point_attempts, log.cover_events, len(env.complete_policy)), (1, 0, 2478))
        local = self.attained_trace["envelope_trace"]["numeric_trace"]
        self.assertEqual((local["service_actions"], local["tail_actions"],
                          local["query_attempts"], local["query_returns"]), (7844, 2415, 45813, 45813))
        fees = fee_pairs(self.session.fee_raw, self.family.nodes)
        rows = numeric_rows(original(log, "point.1.numeric.bin"), self.family.nodes, fees)
        for node, value, row in zip(env.nodes, env.values, rows):
            self.assertEqual((row["node"], row["value"], row["terminal"]),
                (value.index, (value.value.lo, value.value.hi), (node.terminal.lo, node.terminal.hi)))
            self.assertEqual((row["selected"], row["policy_raw"], row["policy_version"]),
                             (value.selected, value.policy_raw, value.policy_version))
        self.assertEqual(len(original(log, "point.1.query_bounds.bin")), 66*45813)
        self.assertFalse(any(r["name"].startswith("point.2.") for r in log.rows))
        self.assertLessEqual(log.total, 64 << 20)
        self.assertEqual(_counters(), self.library_after)

    def test_03_no_repeat_no_fake_bank_and_live_refusal(self):
        wrong = ("0" if self.session.digest[0] != "0" else "1")+self.session.digest[1:]
        for session, expected, code in (
            (self.session, self.session.digest, "ONE_ATTAINED_SELECTION_ATTEMPT"),
            (self.session, wrong, "EXPECTED_SHARED_TABLE_SESSION"),
            ({}, self.session.digest, "NEW_BANK_TABLE_SESSION_REQUIRED")):
            trace, before = {}, self.work.units
            with self.assertRaisesRegex(ValueError, code):
                solve_attained(session, expected_session_digest=expected, work=self.work, trace=trace)
            self.refusals.append(dict(code=code, units=self.work.units-before,
                                      failure=failure(trace["primary"])))
            self.assertEqual(self.work.units-before, 102400)
            self.assertFalse(trace["returned"])
        for cls in (BankFamily, BankTableSession, AttainedPathEvidence):
            with self.assertRaises(TypeError):
                cls()
        trace = {}
        with self.assertRaisesRegex(ValueError, "ACTUAL_BANK_WORDS_REQUIRED"):
            renderer_arguments(self.result, "image", work=self.work, trace=trace)
        self.refusals.append(dict(code="ACTUAL_BANK_WORDS_REQUIRED", failure=failure(trace["primary"])))
        trace = {}
        with self.assertRaises(LiveCompositionDenied) as caught:
            require_live_owner_admission(self.result, work=self.work, trace=trace)
        self.assertEqual(json.loads(caught.exception.record)["actual_owner_calls"], 0)
        self.assertTrue(json.loads(caught.exception.record)["closed_owner_not_reactivated"])
        self.refusals.append(dict(code=caught.exception.code, failure=failure(trace["primary"])))
        self.assertEqual(self.family.journal.point_attempts, 1)
        self.assertEqual(_counters(), self.library_after)

    def test_04_zero_budget_keeps_attempt_and_input(self):
        zero = Work(0, self.work.deadline_ns)
        trace = {}
        with self.assertRaises(BudgetStop):
            solve_attained(self.session, expected_session_digest=self.session.digest, work=zero, trace=trace)
        self.assertEqual((zero.units, zero.attempted_units), (0, 98304))
        self.assertFalse(trace["returned"])
        self.unit_records.append(dict(name="zero_budget", work=zero.snapshot(),
                                      failure=failure(trace["primary"])))
        self.assertEqual(self.family.journal.point_attempts, 1)

    def test_05_new_profile_is_not_source_or_owner_authentication(self):
        from real_is_output_bank_optimized_v2.contract import BankRequest
        from real_is_output_bank_optimized_v2.input_profile import exact_file
        w = Work(100000000, self.work.deadline_ns)
        request = BankRequest("ordinary-no-owner", "/synthetic-repo", "/synthetic-private",
                              "0"*64, 200000, 419077)
        plan = admit_budget(request, w, 0)
        self.assertEqual((WHOLE_FIXED, plan["whole_upper"]), (96904614, 99999999))
        self.assertIsNone(plan["full_monetary_fee"])
        for value, before in ((replace(request, post_owner_bytes_cap=419078), 0),
                              (request, 2)):
            with self.assertRaisesRegex(ValueError, "WHOLE_CHAIN_RESERVATION_BEFORE_OWNER_EFFECT"):
                admit_budget(value, w, before)
        with self.assertRaisesRegex(ValueError, "PREDECLARED_OPTIMIZED_OWNER_BYTES"):
            replace(request, pre_owner_bytes_cap=True).validate()
        self.assertEqual(exact_file("image.pixels.u8")[0], 784)
        with self.assertRaisesRegex(ValueError, "EXACT_OPTIMIZED_PRIVATE_NAME"):
            exact_file("subdir/image.pixels.u8")
        with self.assertRaisesRegex(ValueError, "EXACT_OPTIMIZED_PRIVATE_IDENTITY"):
            exact_file("image.pixels.u8", dict(bytes=True, sha256=exact_file("image.pixels.u8")[1]))
        self.unit_records.append(dict(name="profile_only", plan=plan, work=w.snapshot(),
            owner=None, files_read=0, modules_imported_but_no_models_constructed=True))
        self.assertEqual((w.units, w.calls), (0, 0))

    def test_06_late_path_check_keeps_complete_local_slot(self):
        trace = {}
        m = Meter(self.work, trace, (self.result.envelope, self.session))
        self.__class__.late_trace = trace
        saved = self.family.journal.snapshot()
        self.work.stop_kind = "h36_weight.path_slot"
        caught = None
        try:
            bind_attained_path(self.result.envelope, self.session,
                              self.attained_trace["envelope_trace"], m)
        except OptimizationDeadline as error:
            caught = error
            m.failed(error)
        self.assertIsNotNone(caught)
        self.assertIs(trace["primary"], caught)
        self.assertFalse(trace["returned"])
        self.assertTrue(trace["last_operation"]["returned"])
        row = trace["attained_path_binding"]["rows"][0]
        self.assertEqual((row["slot"], row["action"], row["before"], row["after"]),
                         (35, "wait", (0, 2, 2, 0), (0, 2, 2, 0)))
        self.assertEqual(trace["last_operation"]["value"], row)
        self.assertTrue(self.work.expired)
        self.assertEqual(self.family.journal.snapshot(), saved)
        self.assertEqual(_counters(), self.library_after)
