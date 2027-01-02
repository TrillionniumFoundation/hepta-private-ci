"""Finite, process-local Workflow over the unchanged object-task Session.

The proposal budget counts published proposals. Optional compute admission
reserves a separate persistent method envelope; physical dispatch is not metered.
The caller owns observation/feedback truth and supplies the monotonic clock.
"""

from contextlib import contextmanager, nullcontext
from copy import copy
from dataclasses import asdict, dataclass, replace
from enum import Enum
from threading import RLock
from typing import TYPE_CHECKING
from uuid import uuid4

from .objects import Frame, Goal, _int
from .policy import Model
from .session import Outcome, Proposal, Session

if TYPE_CHECKING:
    from .workflow_compute import ComputeStatus


class Status(Enum):
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    STAGE_EXHAUSTED = "stage_exhausted"
    BUDGET_INFEASIBLE = "budget_infeasible"
    EXPIRED = "expired"
    UNRESOLVED = "unresolved"


class WorkflowStopped(RuntimeError):
    """No action was admitted; an observed deadline may have fenced the owner."""


@dataclass(frozen=True)
class Stage:
    model: Model
    goal: Goal
    attempt_cap: int = 2

    def __post_init__(self):
        if type(self.model) is not Model or type(self.goal) is not Goal:
            raise ValueError("frozen concrete Model and Goal required")
        _int(self.attempt_cap, 1, 8)


@dataclass(frozen=True)
class StageBackends:
    """Fixed references to pre-admitted native kernels; no artifact authority."""

    program_backend: object | None = None
    point_backend: object | None = None


def _checked_backends(stages, backends):
    """Check stage identities without starting Sessions or invoking a kernel."""
    if backends is None:
        return None
    if (
        type(backends) is not tuple
        or len(backends) != len(stages)
        or any(type(binding) is not StageBackends for binding in backends)
    ):
        raise ValueError("one immutable StageBackends binding per stage required")
    for stage, binding in zip(stages, backends):
        program, point = binding.program_backend, binding.point_backend
        if program is not None:
            from .hia_integer import NativeIntegerCell

            if (
                type(program) is not NativeIntegerCell
                or program.weights != stage.model.program
            ):
                raise ValueError(
                    "stage native program must match the exact model weights"
                )
        if point is not None:
            from .hia_point import NativePointHead

            if (
                type(point) is not NativePointHead
                or point.binding["model_id"] != stage.model.identity
            ):
                raise ValueError(
                    "stage native point must bind the exact complete model"
                )
    return backends


@dataclass(frozen=True)
class WorkflowProposal:
    workflow_id: str
    stage: int
    ordinal: int
    proposal: Proposal


@dataclass(frozen=True)
class Completion:
    stage: int
    model_id: str
    session_id: str
    attempts: int
    attempt_cap: int
    verified_revision: int
    verified_ns: int
    proposal: WorkflowProposal


@dataclass(frozen=True)
class Snapshot:
    workflow_id: str
    status: Status
    reason: str
    stage: int
    completed: tuple
    used: int
    remaining: int
    total_budget: int
    deadline_ns: int
    last_time: int
    revision_floor: int
    last_frame: Frame | None
    session_id: str | None
    model_id: str | None
    state: tuple | None
    output: tuple | None
    attempts: int
    attempt_cap: int
    pending: WorkflowProposal | None
    pending_deadline_ns: int | None
    session_count: int
    compute: "ComputeStatus | None" = None


@dataclass(frozen=True)
class _Frontier:
    status: Status = Status.RUNNING
    reason: str = "running"
    stage: int = 0
    completed: tuple = ()
    used: int = 0
    last_time: int = 0
    revision_floor: int = -1
    last_frame: Frame | None = None
    session: Session | None = None
    pending: WorkflowProposal | None = None
    pending_since_ns: int | None = None
    session_count: int = 0


class Workflow:
    """Serialized local state; no reset, replan, resume or device authority.

    Session candidates are exact shallow copies, including identity and progress.
    Only accepted candidates replace the private frontier. Private-field tampering,
    process crashes and callers bypassing this API are outside this local contract.
    """

    __slots__ = (
        "_lock",
        "_identity",
        "_plan",
        "_budget",
        "_deadline",
        "_pending_timeout",
        "_max_age",
        "_backends",
        "_frontier",
        "_compute",
        "_published",
    )

    def __init__(
        self,
        stages,
        *,
        total_attempts,
        start_ns,
        deadline_ns,
        pending_timeout_ns,
        max_age_ns=250_000_000,
        stage_backends=None,
        compute_budget=None,
    ):
        if (
            type(stages) is not tuple
            or not 1 <= len(stages) <= 16
            or any(type(s) is not Stage for s in stages)
        ):
            raise ValueError("immutable plan of 1..16 Stages required")
        self._budget = _int(total_attempts, 1, 128)
        start = _int(start_ns, 0, 2**63 - 1)
        self._deadline = _int(deadline_ns, 1, 2**63 - 1)
        if start >= self._deadline:
            raise ValueError("start must precede the workflow deadline")
        self._pending_timeout = _int(pending_timeout_ns, 1, 2**63 - 1)
        self._max_age = _int(max_age_ns, 1, 10_000_000_000)
        self._backends = _checked_backends(stages, stage_backends)
        self._lock, self._identity, self._plan = RLock(), uuid4().hex, stages
        self._compute = compute_budget
        self._published = None
        if compute_budget is not None:
            from .workflow_compute import WorkflowComputeBudget

            if type(compute_budget) is not WorkflowComputeBudget:
                raise ValueError("concrete WorkflowComputeBudget required")
            compute_budget.bind(
                {
                    "schema": "hepta.workflow.compute-plan.v1",
                    "workflow_id": self._identity,
                    "stages": [
                        {
                            "model_id": stage.model.identity,
                            "goal": asdict(stage.goal),
                            "attempt_cap": stage.attempt_cap,
                            "native_program": self._backends is not None
                            and self._backends[i].program_backend is not None,
                            "native_point": self._backends is not None
                            and self._backends[i].point_backend is not None,
                        }
                        for i, stage in enumerate(stages)
                    ],
                    "total_attempts": self._budget,
                    "start_ns": start,
                    "deadline_ns": self._deadline,
                    "pending_timeout_ns": self._pending_timeout,
                    "max_age_ns": self._max_age,
                }
            )
        with self._charge("construct"):
            frontier = _Frontier(last_time=start)
            if self._budget < len(stages):
                frontier = replace(
                    frontier,
                    status=Status.BUDGET_INFEASIBLE,
                    reason="remaining_stage_lower_bound",
                )
            else:
                frontier = replace(
                    frontier, session=self._open(0, self._budget), session_count=1
                )
            self._frontier = frontier

    @contextmanager
    def _charge(self, action):
        guard = (
            nullcontext() if self._compute is None else self._compute.reserve(action)
        )
        with guard:
            yield
        self._published = self._snapshot()

    def _check_compute(self):
        if self._compute is not None:
            self._compute.require_open()

    def _open(self, index, remaining):
        stage = self._plan[index]
        keywords = {}
        if self._backends is not None:
            binding = self._backends[index]
            keywords = {
                "program_backend": binding.program_backend,
                "point_backend": binding.point_backend,
            }
        session = Session(
            stage.model,
            stage.goal,
            max_attempts=min(stage.attempt_cap, remaining),
            max_age_ns=self._max_age,
            **keywords,
        )
        if (
            session.state != (1, 0, 0, 0)
            or session.output != ("observe",)
            or session.pending is not None
            or session.attempts != 0
        ):
            raise ValueError(
                "stage must start armed/observe without completion or proposal"
            )
        return session

    @staticmethod
    def _clock(frontier, now_ns):
        _int(now_ns, 0, 2**63 - 1)
        if now_ns < frontier.last_time:
            raise ValueError("workflow clock moved backwards")

    def _expiry(self, frontier, now_ns):
        if frontier.status is not Status.RUNNING:
            return frontier
        deadline = now_ns >= self._deadline
        pending_expired = (
            frontier.pending is not None
            and now_ns - frontier.pending_since_ns >= self._pending_timeout
        )
        if deadline or pending_expired:
            return replace(
                frontier,
                status=Status.UNRESOLVED if frontier.pending else Status.EXPIRED,
                reason="workflow_deadline" if deadline else "pending_deadline",
                last_time=now_ns,
            )
        return frontier

    def _admit(self, now_ns):
        frontier = self._frontier
        self._clock(frontier, now_ns)
        if frontier.status is not Status.RUNNING:
            raise WorkflowStopped(frontier.status.value)
        after = self._expiry(frontier, now_ns)
        if after.status is not Status.RUNNING:
            self._frontier = after
            raise WorkflowStopped(after.status.value)
        return frontier

    @staticmethod
    def _coherent(session):
        if (
            bool(session.state[1]) != (session.pending is not None)
            or (session.pending is not None and (session.state[2] or session.state[3]))
            or (session.state[2] and session.state[3])
        ):
            raise ValueError("program and Session pending/terminal states disagree")

    def _snapshot(self):
        f, s = self._frontier, self._frontier.session
        return Snapshot(
            self._identity,
            f.status,
            f.reason,
            f.stage,
            f.completed,
            f.used,
            self._budget - f.used,
            self._budget,
            self._deadline,
            f.last_time,
            f.revision_floor,
            f.last_frame,
            None if s is None else s.session_id,
            None if s is None else s.model.identity,
            None if s is None else s.state,
            None if s is None else s.output,
            0 if s is None else s.attempts,
            0 if s is None else s.max_attempts,
            f.pending,
            None
            if f.pending is None
            else min(self._deadline, f.pending_since_ns + self._pending_timeout),
            f.session_count,
        )

    def snapshot(self):
        with self._lock:
            if self._compute is None:
                return self._snapshot()
            accounting = self._compute.snapshot()
            if not accounting.closed:
                self._published = self._snapshot()
            return replace(self._published, compute=accounting)

    def poll(self, *, now_ns):
        """Observe a supplied time even with no valid Frame; never synthesize feedback."""
        with self._lock:
            self._check_compute()
            self._clock(self._frontier, now_ns)
            self._frontier = replace(
                self._expiry(self._frontier, now_ns), last_time=now_ns
            )
            self._published = self._snapshot()
            return self._published

    def observe(self, frame, *, now_ns):
        with self._lock, self._charge("observe"):
            f = self._admit(now_ns)
            if type(frame) is not Frame or frame.revision < f.revision_floor:
                raise ValueError(
                    "typed observation at the workflow revision floor required"
                )
            if f.last_frame is not None and (
                frame.observed_ns < f.last_frame.observed_ns
                or (frame.revision == f.last_frame.revision and frame != f.last_frame)
            ):
                raise ValueError(
                    "workflow observation history changed or moved backwards"
                )
            session = copy(f.session)
            proposal = session.observe(frame, now_ns=now_ns)
            self._coherent(session)
            if session.state[2] or "complete" in session.output:
                raise ValueError(
                    "observe cannot complete a stage without its verified proposal"
                )
            delta = session.attempts - f.session.attempts
            if delta != int(proposal is not None) or f.used + delta > self._budget:
                raise ValueError("Session proposal/attempt budget mismatch")
            ticket = (
                None
                if proposal is None
                else WorkflowProposal(self._identity, f.stage, f.used + 1, proposal)
            )
            pending = f.pending if ticket is None else ticket
            if session.pending is not (None if pending is None else pending.proposal):
                raise ValueError("Session changed the exact pending proposal")
            after = replace(
                f,
                session=session,
                used=f.used + delta,
                last_time=now_ns,
                revision_floor=frame.revision,
                last_frame=frame,
                pending=pending,
                pending_since_ns=f.pending_since_ns if ticket is None else now_ns,
            )
            if session.state[3] or "stop" in session.output:
                after = (
                    replace(
                        f,
                        status=Status.UNRESOLVED,
                        reason="program_stop_with_pending",
                        last_time=now_ns,
                        revision_floor=frame.revision,
                        last_frame=frame,
                    )
                    if pending is not None
                    else replace(after, status=Status.FAILED, reason="program_stopped")
                )
            self._frontier = after
            return ticket

    def revalidate(self, ticket, frame, *, now_ns):
        """Check the original handle; this return grants no dispatch authority."""
        with self._lock:
            self._check_compute()
            f = self._admit(now_ns)
            if ticket is not f.pending or ticket is None or type(frame) is not Frame:
                raise ValueError("exact live Workflow proposal handle required")
            session = copy(f.session)
            session.revalidate(ticket.proposal, frame, now_ns=now_ns)
            self._frontier = replace(f, session=session, last_time=now_ns)
            self._published = self._snapshot()
            return ticket

    def feedback(self, ticket, outcome, *, observed_revision, now_ns):
        with self._lock, self._charge("feedback"):
            f = self._admit(now_ns)
            if ticket is not f.pending or ticket is None:
                raise ValueError("exact live Workflow proposal handle required")
            _int(observed_revision, 0, 2**63 - 1)
            if observed_revision < f.revision_floor:
                raise ValueError("feedback precedes the workflow revision floor")
            session = copy(f.session)
            session.feedback(
                ticket.proposal,
                outcome,
                observed_revision=observed_revision,
                now_ns=now_ns,
            )
            self._coherent(session)
            after = replace(
                f,
                session=session,
                pending=None,
                pending_since_ns=None,
                last_time=now_ns,
                revision_floor=observed_revision,
            )
            if outcome is Outcome.POSTCONDITION_OBSERVED:
                if session.state != (0, 0, 1, 0) or session.output != ("complete",):
                    raise ValueError(
                        "verified receipt must complete its original Session"
                    )
                receipt = Completion(
                    f.stage,
                    session.model.identity,
                    session.session_id,
                    session.attempts,
                    session.max_attempts,
                    observed_revision,
                    now_ns,
                    ticket,
                )
                after = replace(after, completed=f.completed + (receipt,))
                left = len(self._plan) - len(after.completed)
                if left == 0:
                    after = replace(
                        after, status=Status.SUCCEEDED, reason="all_stages_verified"
                    )
                elif self._budget - f.used < left:
                    after = replace(
                        after,
                        status=Status.BUDGET_INFEASIBLE,
                        reason="remaining_stage_lower_bound",
                    )
                else:
                    after = replace(
                        after,
                        stage=f.stage + 1,
                        session=self._open(f.stage + 1, self._budget - f.used),
                        session_count=f.session_count + 1,
                    )
            else:
                if session.state[2] or "complete" in session.output:
                    raise ValueError("non-verified feedback cannot complete a stage")
                if outcome is Outcome.EFFECT_UNCERTAIN:
                    # Accept the bound uncertainty receipt, but retain the original
                    # unresolved proposal/frontier instead of publishing its clear.
                    after = replace(
                        f,
                        status=Status.UNRESOLVED,
                        reason="feedback_uncertain",
                        last_time=now_ns,
                        revision_floor=observed_revision,
                    )
                elif session.state[3] or "stop" in session.output:
                    after = replace(
                        after, status=Status.FAILED, reason="feedback_" + outcome.value
                    )
                elif self._budget - f.used < len(self._plan) - len(f.completed):
                    after = replace(
                        after,
                        status=Status.BUDGET_INFEASIBLE,
                        reason="remaining_stage_lower_bound",
                    )
                elif session.attempts >= session.max_attempts:
                    after = replace(
                        after, status=Status.STAGE_EXHAUSTED, reason="local_attempt_cap"
                    )
            self._frontier = after
            return self._snapshot()
