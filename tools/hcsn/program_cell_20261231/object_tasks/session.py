"""Compiled task lifecycle, emitting proposals without device I/O."""
from dataclasses import dataclass
from enum import Enum
from uuid import uuid4
from .objects import Frame, Goal, Node, _int, select
from .policy import Model


class Outcome(Enum):
    POSTCONDITION_OBSERVED = "verified"
    NO_EFFECT_CONFIRMED = "no_effect"
    EFFECT_UNCERTAIN = "uncertain"


@dataclass(frozen=True)
class Proposal:
    session_id: str
    model_id: str
    ordinal: int
    frame: Frame
    node: Node
    point: tuple


class Session:
    """Task-local state; observations and outcome truth belong to the caller.

    The session identity isolates equal tasks; it grants no device authority.
    Invalid observations, proposals and failed model steps leave state unchanged.
    """
    def __init__(self, model, goal, *, max_attempts=2, max_age_ns=250_000_000,
                 program_backend=None, point_backend=None):
        if not isinstance(model, Model) or not isinstance(goal, Goal):
            raise ValueError("typed model and goal required")
        if program_backend is not None:
            from .hia_integer import NativeIntegerCell
            if not isinstance(program_backend, NativeIntegerCell) or program_backend.weights != model.program:
                raise ValueError("native program backend must match the exact model weights")
        if point_backend is not None:
            from .hia_point import NativePointHead
            if (type(point_backend) is not NativePointHead or type(model) is not Model
                    or point_backend.binding["model_id"] != model.identity):
                raise ValueError("native point backend must bind the exact complete model")
        self.program_backend, self.point_backend = program_backend, point_backend
        attempts = _int(max_attempts, 1, 8)
        age = _int(max_age_ns, 1, 10_000_000_000)
        state, output = model.step(model.program.initial_state, "start",
                                   kernel=None if program_backend is None else program_backend.forward)
        self.model, self.goal = model, goal
        self.session_id = uuid4().hex
        self.max_attempts, self.max_age_ns = attempts, age
        self.state, self.output = state, output
        self.attempts = 0
        self.pending = None
        self.last_revision = -1
        self.last_frame = None
        self.last_time = -1

    def _step(self, state, event):
        backend = self.program_backend
        return self.model.step(state, event, kernel=None if backend is None else backend.forward)

    def _clock(self, now_ns):
        _int(now_ns, 0, 2**63-1)
        if now_ns < self.last_time:
            raise ValueError("physical clock moved backwards")

    def observe(self, frame, *, now_ns):
        if not isinstance(frame, Frame):
            raise ValueError("typed frame required")
        self._clock(now_ns)
        if frame.observed_ns > now_ns or frame.revision < self.last_revision:
            raise ValueError("future observation or stale revision")
        if self.last_frame is not None:
            if frame.revision == self.last_frame.revision and frame != self.last_frame:
                raise ValueError("same revision has different observation contents")
            if frame.observed_ns < self.last_frame.observed_ns:
                raise ValueError("observation time moved backwards")
        if now_ns-frame.observed_ns > self.max_age_ns or self.pending is not None:
            nodes, event = (), "tick"
        else:
            nodes, event = select(frame, self.goal)
            if event == "candidate" and self.attempts >= self.max_attempts:
                event = "cancel"
        state, output = self._step(self.state, event)
        attempts, pending, proposal = self.attempts, self.pending, None
        if "act" in output:
            if (event != "candidate" or len(nodes) != 1 or pending is not None
                    or output != ("act",) or self.state[2] or self.state[3]
                    or attempts >= self.max_attempts):
                raise ValueError("program action lacks a unique fresh eligible observation")
            point = (self.model.point(nodes[0].bounds) if self.point_backend is None
                     else self.point_backend.point(self.model, nodes[0].bounds))
            attempts += 1
            proposal = Proposal(self.session_id, self.model.identity, attempts, frame, nodes[0], point)
            pending = proposal
        # Publish only after selection, model execution and point construction succeed.
        self.state, self.output = state, output
        self.attempts, self.pending = attempts, pending
        self.last_time, self.last_revision, self.last_frame = now_ns, frame.revision, frame
        return proposal

    def revalidate(self, proposal, frame, *, now_ns):
        if not isinstance(proposal, Proposal) or not isinstance(frame, Frame):
            raise ValueError("typed proposal and frame required")
        self._clock(now_ns)
        if (proposal.session_id != self.session_id or self.pending is None or proposal != self.pending
                or frame != proposal.frame or frame != self.last_frame or frame.revision != self.last_revision
                or frame.observed_ns > now_ns or now_ns-frame.observed_ns > self.max_age_ns):
            raise ValueError("proposal no longer matches the current observation")
        self.last_time = now_ns
        return proposal

    def feedback(self, proposal, outcome, *, observed_revision, now_ns):
        self._clock(now_ns)
        _int(observed_revision, 0, 2**63-1)
        if (not isinstance(proposal, Proposal) or proposal.session_id != self.session_id
                or self.pending is None or proposal != self.pending or not isinstance(outcome, Outcome)):
            raise ValueError("feedback must bind the exact pending proposal")
        if observed_revision <= proposal.frame.revision or observed_revision < self.last_revision:
            raise ValueError("outcome must be from a later observation")
        state, output = self._step(self.state, outcome.value)
        if "act" in output:
            raise ValueError("feedback cannot issue an action without a fresh observation")
        self.state, self.output = state, output
        self.pending = None
        # Keep the last actual Frame; this receipt advances only the revision floor.
        self.last_revision, self.last_time = observed_revision, now_ns
        return self.output
