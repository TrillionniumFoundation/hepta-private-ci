"""Ordinary numeric/retention tests; no owner, Torch, model, native runner or new oracle."""
import json
import unittest
from dataclasses import replace
from time import monotonic_ns

from causal_information_tree_v1 import tree_contract as tree, tree_solver
from finite_census_interval_v2 import interval_fixed as fixed
from four_modal_joint_v1 import four_contract as old
from h36_p256_fixed_family_v1.inherited_work import Work, BudgetStop, OptimizationDeadline
from h36_p256_fixed_family_v1.policy import FrozenPolicy, FrozenStep
from h36_p256_fixed_family_v1.numerics import enclose_policy, _fee, ONE_SLOT_RESERVATION


def fresh_work(limit=10000000):
    return Work(limit, monotonic_ns() + 15000000000)


def waiting(slot, progress, tail=False):
    rows = tuple(FrozenStep(i, progress, "wait", progress, True,
        old.slot_fee(progress, "wait"), old.NEXT_COST["wait"]) for i in range(slot, 36))
    return FrozenPolicy(slot, progress, tail, rows, old.terminal_loss(progress),
                        "1"*64, "2"*64, "3"*64, "4"*64)


class StopAtReturn(Work):
    def __init__(self, trace, stage):
        super().__init__(10000000, monotonic_ns() + 15000000000)
        self.trace, self.stage = trace, stage
        self.marker = OptimizationDeadline("ordinary retained-return checkpoint")

    def check(self):
        super().check()
        ready = (self.trace.get("provisional") is not None if self.stage == "final"
            else bool(self.trace.get("calls")) and self.trace["calls"][-1]["local_returned"])
        if ready:
            self.expired = True
            raise self.marker


class CompletePathTests(unittest.TestCase):
    def test_single_slot_preserves_true_terminal_fee_and_prior_work(self):
        policy, trace, work = waiting(35, (32, 2, 1, 0)), {}, fresh_work()
        work.take("earlier.owner.audit", 17)
        start = tree_solver.WORK["solves"]
        result = enclose_policy(policy, work=work, trace=trace)
        self.assertIs(trace["work"], work)
        self.assertEqual(work.by_kind["earlier.owner.audit"], 17)
        self.assertEqual(tree_solver.WORK["solves"] - start, 1)
        self.assertEqual((trace["solve_attempts"], trace["solve_returns"]), (1, 1))
        self.assertEqual(result.terminal_interval, fixed.rational(-policy.terminal_ticks, old.SCALE))
        call = trace["calls"][0]
        self.assertEqual(call["input"].nodes[1].terminal, result.terminal_interval)
        self.assertEqual(call["input"].nodes[0].actions[0].fee,
                         fixed.rational(policy.steps[0].fee_ticks, old.SCALE))
        self.assertEqual(call["delta"]["tree.action_backups"], 1)
        self.assertEqual(call["delta"]["tree.risk_point_calls"], 2)
        self.assertEqual(call["delta"]["tree.probability_terms"], 2)
        self.assertTrue(call["local_returned"] and call["outer_completed"])
        self.assertTrue(trace["returned"])
        self.assertLessEqual(-4*fixed.SCALE, result.value.lo)
        self.assertLessEqual(result.value.lo, result.value.hi)
        self.assertLessEqual(result.value.hi, 0)
        saved = json.loads(result.evidence_raw)
        self.assertEqual(saved["calls"][0]["input"]["nodes"][1]["terminal"],
                         {"lo":result.terminal_interval.lo, "hi":result.terminal_interval.hi})
        self.assertEqual(json.loads(result.policy_raw)["policy"]["steps"][0]["slot"], 35)

    def test_two_slots_equal_original_complete_horizon_two_chain(self):
        policy, trace, work = waiting(34, (32, 2, 0, 0)), {}, fresh_work()
        start = tree_solver.WORK["solves"]
        result = enclose_policy(policy, work=work, trace=trace)
        nodes = tuple(tree.Node(None, (tree.Action("slot_" + str(row.slot),
            _fee(row.fee_ticks), True, (tree.Branch(i+1, 1, 1),)),))
            for i, row in enumerate(policy.steps))
        whole = tree.Problem(2, nodes + (tree.Node(result.terminal_interval, ()),))
        original = work.atomic("ordinary.original_horizon_two", 2*ONE_SLOT_RESERVATION,
                               tree_solver.solve, whole)
        self.assertEqual(original.nodes[0].value, result.value)
        self.assertEqual(tree_solver.WORK["solves"] - start, 3)
        self.assertEqual([x["slot"] for x in trace["calls"]], [35, 34])
        self.assertEqual(trace["calls"][1]["input"].nodes[1].terminal,
                         trace["calls"][0]["solution"].nodes[0].value)

    def test_existing_tail_uses_real_remaining_slots_not_progress_layer(self):
        policy, trace = waiting(34, (0, 0, 0, 0), True), {}
        result = enclose_policy(policy, work=fresh_work(), trace=trace)
        self.assertEqual(len(result.calls), 2)
        self.assertEqual([row.slot for row in result.source.steps], [34, 35])
        self.assertEqual(trace["solve_attempts"], 2)
        self.assertEqual(result.source.terminal_ticks, old.terminal_loss((0, 0, 0, 0)))
        self.assertTrue(all(row.action == "wait" for row in result.source.steps))

    def test_invalid_inputs_fail_before_any_original_solve(self):
        policy = waiting(35, (32, 2, 1, 0))
        invalid = (
            replace(policy, terminal_ticks=-1),
            replace(policy, terminal_ticks=4*old.SCALE+1),
            replace(policy, terminal_ticks=True),
            replace(policy, steps=(replace(policy.steps[0], fee_ticks=policy.steps[0].fee_ticks+1),)),
            replace(policy, steps=(replace(policy.steps[0], slot=True),)),
            replace(policy, steps=()),
        )
        start = tree_solver.WORK["solves"]
        for item in invalid:
            with self.subTest(item=item):
                trace = {}
                with self.assertRaises(ValueError) as caught:
                    enclose_policy(item, work=fresh_work(), trace=trace)
                self.assertIs(trace["primary"], caught.exception)
                self.assertEqual(trace["solve_attempts"], 0)
                self.assertFalse(trace["returned"])
        self.assertEqual(tree_solver.WORK["solves"], start)
        for ticks in (True, -1, old.SCALE//32+1):
            with self.assertRaises(ValueError):
                _fee(ticks)

    def test_budget_failure_retains_input_without_a_false_solve_attempt(self):
        trace, work = {}, fresh_work(1000)
        start = tree_solver.WORK["solves"]
        with self.assertRaises(BudgetStop) as caught:
            enclose_policy(waiting(35, (32, 2, 1, 0)), work=work, trace=trace)
        self.assertIs(trace["primary"], caught.exception)
        self.assertEqual(trace["solve_attempts"], 0)
        self.assertEqual(tree_solver.WORK["solves"], start)
        self.assertEqual(len(trace["calls"]), 1)
        self.assertIs(trace["calls"][0]["primary"], caught.exception)
        self.assertIsNotNone(trace["calls"][0]["input"])
        self.assertIsNone(trace["calls"][0]["before"])
        self.assertGreater(work.attempted_units, work.limit)
        self.assertGreater(work.units, 0)

    def test_local_return_then_deadline_keeps_solution_and_counter_prefix(self):
        trace = {}
        work = StopAtReturn(trace, "local")
        with self.assertRaises(OptimizationDeadline) as caught:
            enclose_policy(waiting(35, (32, 2, 1, 0)), work=work, trace=trace)
        self.assertIs(caught.exception, work.marker)
        self.assertIs(trace["primary"], work.marker)
        self.assertEqual((trace["solve_attempts"], trace["solve_returns"]), (1, 1))
        call = trace["calls"][0]
        self.assertTrue(call["local_returned"])
        self.assertFalse(call["outer_completed"])
        self.assertIsNotNone(call["solution"])
        self.assertEqual(call["delta"]["tree.solves"], 1)
        self.assertIs(call["secondary"][0][0], work.marker)
        self.assertFalse(trace["returned"])
        self.assertGreaterEqual(work.units, ONE_SLOT_RESERVATION)

    def test_final_checkpoint_keeps_complete_provisional_evidence(self):
        trace = {}
        work = StopAtReturn(trace, "final")
        with self.assertRaises(OptimizationDeadline) as caught:
            enclose_policy(waiting(35, (32, 2, 1, 0)), work=work, trace=trace)
        self.assertIs(caught.exception, work.marker)
        self.assertIs(trace["primary"], work.marker)
        self.assertIsNotNone(trace["provisional"])
        self.assertFalse(trace["returned"])
        self.assertTrue(trace["calls"][0]["outer_completed"])
        saved = json.loads(trace["provisional"].evidence_raw)
        self.assertEqual(saved["solve_attempts"], 1)
        self.assertEqual(saved["solve_returns"], 1)
        self.assertGreaterEqual(work.units, ONE_SLOT_RESERVATION)
