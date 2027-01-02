"""Integration contracts for compute admission; no native or device execution."""

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from research.ndu_portfolio_continuation_20261229.natural_inputs.durable_state_v1.budget_types import (
    BudgetError,
    Cost,
)
from research.ndu_portfolio_continuation_20261229.natural_inputs.durable_state_v1.durable_owner import (
    DurableOwner,
)
from .objects import Frame, Goal, Node
from .policy import Model
from .session import Outcome
from .workflow_compute import WorkflowComputeBudget
from .workflow_owner import Stage, Status, Workflow


PARENT = (
    Path(__file__).resolve().parents[4]
    / "research/hcsn/stem_weight_programming_20270101/trace_repair_r2"
    / "candidate_attempt1/PARENT.model.json"
)
OBJECTIVE = "a" * 64


class WorkflowComputeContracts(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "owner.sqlite"
        self.owner = DurableOwner.create(self.path)
        self.model = Model.loads(PARENT.read_bytes())

    def make(
        self, labels=("one",), *, calls=12, operations=20, run="run", process="process"
    ):
        self.owner.create_run(run, Cost(neural_calls=calls), OBJECTIVE, operations)
        budget = WorkflowComputeBudget(self.owner, run, process, OBJECTIVE)
        return self.construct(budget, labels), budget

    def construct(self, budget, labels=("one",)):
        return Workflow(
            tuple(Stage(self.model, Goal("button", label), 2) for label in labels),
            total_attempts=4,
            start_ns=0,
            deadline_ns=1000,
            pending_timeout_ns=100,
            compute_budget=budget,
        )

    @staticmethod
    def frame(label, revision, now):
        return Frame(
            revision,
            now,
            100,
            100,
            (Node("object-" + label, "button", label, (10, 20, 50, 60)),),
        )

    def accounting(self, run="run"):
        observed = self.owner.inspect(run)
        return (
            observed["run"]["remaining"]["neural_calls"],
            observed["run"]["used_operations"],
            [row["status"] for row in observed["processes"]],
        )

    def test_two_stages_reserve_before_every_program_entry(self):
        original = Model.step
        seen = []

        def record(model, state, event, **keywords):
            remaining, used, statuses = self.accounting()
            self.assertEqual(statuses, ["pending"])
            seen.append((event, remaining, used))
            return original(model, state, event, **keywords)

        with patch.object(Model, "step", record):
            flow, _ = self.make(("one", "two"))
            first = flow.observe(self.frame("one", 0, 1), now_ns=1)
            flow.revalidate(first, first.proposal.frame, now_ns=2)
            flow.poll(now_ns=2)
            flow.feedback(
                first, Outcome.POSTCONDITION_OBSERVED, observed_revision=1, now_ns=3
            )
            second = flow.observe(self.frame("two", 2, 4), now_ns=4)
            flow.feedback(
                second, Outcome.POSTCONDITION_OBSERVED, observed_revision=3, now_ns=5
            )
        self.assertEqual(
            seen,
            [
                ("start", 11, 1),
                ("candidate", 8, 2),
                ("verified", 6, 3),
                ("start", 6, 3),
                ("candidate", 3, 4),
                ("verified", 1, 5),
            ],
        )
        self.assertEqual(
            (flow.snapshot().status, flow.snapshot().used), (Status.SUCCEEDED, 2)
        )
        self.assertEqual(self.accounting(), (1, 5, ["active"]))
        self.assertEqual(
            DurableOwner(self.path).inspect("run"), self.owner.inspect("run")
        )

    def test_construction_exhaustion_never_enters_program(self):
        self.owner.create_run("run", Cost(neural_calls=0), OBJECTIVE)
        budget = WorkflowComputeBudget(self.owner, "run", "process", OBJECTIVE)
        with patch.object(
            Model, "step", side_effect=AssertionError("unexpected compute")
        ) as step:
            with self.assertRaises(BudgetError):
                self.construct(budget)
        self.assertEqual(step.call_count, 0)
        self.assertEqual(self.accounting(), (0, 0, ["active"]))
        self.assertTrue(budget.snapshot().closed)

    def test_point_failure_keeps_charge_and_previous_published_view(self):
        flow, _ = self.make()
        before = flow.snapshot()
        with patch.object(Model, "point", side_effect=RuntimeError("point failure")):
            with self.assertRaisesRegex(RuntimeError, "point failure"):
                flow.observe(self.frame("one", 0, 1), now_ns=1)
        after = flow.snapshot()
        self.assertEqual(replace(after, compute=before.compute), before)
        self.assertEqual(
            (after.compute.closed, after.compute.failure_phase), (True, "execution")
        )
        self.assertEqual(self.accounting(), (8, 2, ["failed"]))
        with self.assertRaises(BudgetError):
            flow.poll(now_ns=2)

    def test_failed_future_start_retains_original_pending_and_prevents_recompute(self):
        flow, _ = self.make(("one", "two"))
        ticket = flow.observe(self.frame("one", 0, 1), now_ns=1)
        before = flow.snapshot()
        original, seen = Model.step, []

        def fail_start(model, state, event, **keywords):
            self.assertEqual(self.accounting(), (6, 3, ["pending"]))
            seen.append(event)
            if event == "start":
                raise RuntimeError("future start failure")
            return original(model, state, event, **keywords)

        with patch.object(Model, "step", fail_start):
            with self.assertRaisesRegex(RuntimeError, "future start failure"):
                flow.feedback(
                    ticket,
                    Outcome.POSTCONDITION_OBSERVED,
                    observed_revision=1,
                    now_ns=2,
                )
            with self.assertRaises(BudgetError):
                flow.feedback(
                    ticket,
                    Outcome.POSTCONDITION_OBSERVED,
                    observed_revision=2,
                    now_ns=3,
                )
        after = flow.snapshot()
        self.assertEqual(seen, ["verified", "start"])
        self.assertIs(after.pending, ticket)
        self.assertEqual(replace(after, compute=before.compute), before)
        self.assertEqual(self.accounting(), (6, 3, ["failed"]))
        with self.assertRaises(BudgetError):
            flow.revalidate(ticket, ticket.proposal.frame, now_ns=3)

    def test_completion_failure_before_commit_fails_without_refund(self):
        flow, _ = self.make()
        ticket = flow.observe(self.frame("one", 0, 1), now_ns=1)
        before = flow.snapshot()
        with patch.object(
            self.owner, "complete_state", side_effect=OSError("before commit")
        ):
            with self.assertRaisesRegex(OSError, "before commit"):
                flow.feedback(
                    ticket,
                    Outcome.POSTCONDITION_OBSERVED,
                    observed_revision=1,
                    now_ns=2,
                )
        after = flow.snapshot()
        self.assertEqual(replace(after, compute=before.compute), before)
        self.assertEqual(
            (after.compute.failure_phase, after.compute.settlement),
            ("completion", "failed_recorded"),
        )
        self.assertEqual(self.accounting(), (6, 3, ["failed"]))

    def test_completion_failure_after_commit_stays_closed_without_replay(self):
        flow, _ = self.make()
        ticket = flow.observe(self.frame("one", 0, 1), now_ns=1)
        before, complete = flow.snapshot(), self.owner.complete_state

        def lost_return(*args, **keywords):
            complete(*args, **keywords)
            raise OSError("after commit")

        with patch.object(self.owner, "complete_state", lost_return):
            with self.assertRaisesRegex(OSError, "after commit"):
                flow.feedback(
                    ticket,
                    Outcome.POSTCONDITION_OBSERVED,
                    observed_revision=1,
                    now_ns=2,
                )
        after = flow.snapshot()
        self.assertEqual(replace(after, compute=before.compute), before)
        self.assertEqual(after.compute.settlement, "completion_unresolved")
        self.assertEqual(self.accounting(), (6, 3, ["active"]))
        with patch.object(
            Model, "step", side_effect=AssertionError("unexpected replay")
        ) as step:
            with self.assertRaises(BudgetError):
                flow.feedback(
                    ticket,
                    Outcome.POSTCONDITION_OBSERVED,
                    observed_revision=2,
                    now_ns=3,
                )
        self.assertEqual(step.call_count, 0)

    def test_two_consumers_share_one_run_operation_limit(self):
        first, budget = self.make(operations=2)
        second_budget = WorkflowComputeBudget(self.owner, "run", "second", OBJECTIVE)
        second = self.construct(second_budget)
        self.assertEqual(self.accounting(), (10, 2, ["active", "active"]))
        with patch.object(
            Model, "step", side_effect=AssertionError("unexpected compute")
        ) as step:
            for flow in (first, second):
                with self.assertRaises(BudgetError):
                    flow.observe(self.frame("one", 0, 1), now_ns=1)
            with self.assertRaises(BudgetError):
                self.construct(budget)
        self.assertEqual(step.call_count, 0)
        self.assertEqual(self.accounting(), (10, 2, ["active", "active"]))


if __name__ == "__main__":
    unittest.main()
