"""Persistent compute admission for a process-local Workflow.

This consumes the existing DurableOwner. Stored bytes are accounting receipts,
not a Workflow/Session codec; this module provides no cross-process resume.
"""

from contextlib import contextmanager
from dataclasses import dataclass
from threading import RLock
from uuid import uuid4

from research.ndu_portfolio_continuation_20261229.natural_inputs.durable_state_v1.budget_types import (
    Binding,
    BudgetError,
    Cost,
    Frontier,
    Ticket,
    action_set_digest,
    canonical,
    digest,
    digest_json,
    identifier,
)
from research.ndu_portfolio_continuation_20261229.natural_inputs.durable_state_v1.durable_owner import (
    DurableOwner,
)


_PROFILE = "hepta.workflow.compute-admission.v1"
_BOUNDS = (("construct", 1, 0), ("observe", 1, 2), ("feedback", 2, 0))
_ACTIONS = tuple(action for action, _, _ in _BOUNDS)
_RESOURCE_PROFILE = {
    "schema": _PROFILE,
    "cost_axis": "neural_calls",
    "unit": "one Program forward or one Point axis entry",
    "method_bounds": [
        {"action": action, "program": program, "point_axes": point}
        for action, program, point in _BOUNDS
    ],
    "unused_axes_are_not_measurements": ["dense_macs", "events", "output_bytes"],
    "refund_unused_or_failed_reservations": False,
}


@dataclass(frozen=True)
class ComputeStatus:
    closed: bool
    last_completed_frontier: Frontier | None
    attempted_ticket: Ticket | None
    action: str | None
    failure_phase: str | None
    failure_type: str | None
    settlement: str | None


class WorkflowComputeBudget:
    """One-use consumer binding; all balances and operation IDs live in the owner.

    The host creates the run and fixes its limits/objective before constructing
    this consumer. A failure fences this instance, including uncertain database
    completion. It cannot reset limits, refund, clone balances or resume a task.
    """

    def __init__(self, owner, run_id, process_id, objective_digest):
        if type(owner) is not DurableOwner:
            raise BudgetError("the existing concrete DurableOwner is required")
        identifier(run_id)
        identifier(process_id)
        digest(objective_digest)
        self._owner = owner
        self._run_id = run_id
        self._process_id = process_id
        self._objective = objective_digest
        self._lock = RLock()
        self._bound = False
        self._closed = True
        self._frontier = None
        self._plan = None
        self._ticket = self._action = self._failure_phase = None
        self._failure_type = self._settlement = None

    def bind(self, plan):
        """Register immutable accounting inputs before Workflow construction."""
        with self._lock:
            if self._bound:
                raise BudgetError("compute consumer is already bound")
            # Store only canonical immutable bytes; the caller keeps no mutable
            # reference to this receipt. Workflow supplies the validated plan.
            encoded = canonical(plan)
            self._plan = encoded
            binding = Binding(
                model_generation=digest_json(
                    [stage["model_id"] for stage in plan["stages"]]
                ),
                objective_digest=self._objective,
                legal_actions_digest=action_set_digest(_ACTIONS),
                support_digest=digest_json(plan),
                resource_profile_digest=digest_json(_RESOURCE_PROFILE),
            )
            payload = self._payload(None)
            self._bound = True
            self._frontier = self._owner.register_state(
                self._run_id,
                self._process_id,
                binding,
                digest_json({"payload": payload.decode("utf-8")}),
                payload,
                _ACTIONS,
            )
            self._closed = False

    def _payload(self, operation):
        return canonical(
            {
                "schema": _PROFILE,
                "state_kind": "compute_receipt_only",
                "workflow_resumable": False,
                "plan_canonical_json": self._plan,
                "resource_profile": _RESOURCE_PROFILE,
                "last_operation": operation,
            }
        ).encode("utf-8")

    def require_open(self):
        """Prevent exposure of live handles after uncertain or failed execution."""
        with self._lock:
            if not self._bound or self._closed:
                raise BudgetError("compute consumer is closed; no task resume")

    def snapshot(self):
        """Read accounting evidence without resuming or invoking the Workflow."""
        with self._lock:
            return ComputeStatus(
                self._closed,
                self._frontier,
                self._ticket,
                self._action,
                self._failure_phase,
                self._failure_type,
                self._settlement,
            )

    @contextmanager
    def reserve(self, action):
        """Commit the full method envelope before its first possible model call."""
        with self._lock:
            self.require_open()
            if action not in _ACTIONS:
                raise BudgetError("method is outside the fixed compute profile")
            _, program, point = next(row for row in _BOUNDS if row[0] == action)
            self._closed = True
            self._action = action
            self._ticket = None
            phase = "admission"
            ticket = None
            try:
                ticket = self._owner.admit(
                    self._frontier,
                    uuid4().hex,
                    action,
                    Cost(neural_calls=program + point),
                )
                self._ticket = ticket
                phase = "execution"
                yield ticket
                phase = "completion"
                payload = self._payload(
                    {
                        "operation_id": ticket.operation_id,
                        "action": action,
                        "epoch": ticket.frontier.epoch,
                        "revision": ticket.frontier.revision,
                        "reserved_program": program,
                        "reserved_point_axes": point,
                    }
                )
                completed = self._owner.complete_state(
                    ticket,
                    digest_json({"payload": payload.decode("utf-8")}),
                    payload,
                )
            except BaseException as error:
                self._failure_phase = phase
                self._failure_type = type(error).__name__
                self._settlement = "admission_result_unknown"
                if ticket is not None:
                    try:
                        self._owner.fail_pending(ticket)
                        self._settlement = "failed_recorded"
                    except BaseException as settlement_error:
                        self._settlement = "completion_unresolved"
                        error.add_note(
                            "No automatic retry or refund; accounting completion "
                            "is unresolved: " + type(settlement_error).__name__
                        )
                raise
            else:
                self._frontier = completed
                self._closed = False
