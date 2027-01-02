"""Explicit boundaries for a finite declared-law coordinate poll.

No implementation of a physical verifier, checkpoint writer or owner is supplied.
A digest binds bytes; it does not authenticate the assertions in those bytes.
Controller methods must be called serially. Boundary, Owner and sink callbacks
must not re-enter the same controller instance. No concurrent-call safety is
provided or enforced by locks or re-entry guards.
"""
from dataclasses import dataclass
from fractions import Fraction as F

from cell_global_mm_adapter import Parameters
from cell_terminal_law import FrozenLaw

MAX_COORDINATES = 8
BASE_ROLES = ("fixed_objective_and_coverage", "exact_parameterization",
              "whole_menu_feasibility", "whole_menu_budget")
ACCURACY_ROLES = ("uniform_oracle_accuracy", "projected_gradient_regularity")
BLOCKED = frozenset(("UNKNOWN", "INCOMPLETE", "NUMERIC_LIMIT", "BUDGET_LIMIT",
                     "INFEASIBLE", "STALE", "CANCELLED", "REFUSED", "ERROR"))


@dataclass(frozen=True)
class ProofSource:
    role: str
    content: bytes


@dataclass(frozen=True)
class Accuracy:
    old_gap_coefficient: F
    new_gap_coefficient: F
    interval_coefficient: F
    gradient_lipschitz: F
    sources: tuple


@dataclass(frozen=True)
class PollRequest:
    label: str
    checkpoint: bytes
    axes: bytes
    coordinates: tuple
    baseline: FrozenLaw
    parameters: Parameters
    alpha: F
    tau: F
    sigma: F
    alpha_min: F
    tolerance: F
    search_cost_scope: str
    sources: tuple


@dataclass(frozen=True)
class Observation:
    original_attempt: bytes
    checkpoint: bytes
    coordinates: tuple
    candidate: FrozenLaw
    new_gap_upper: object
    extra_debit: F
    accuracy_source: bytes
    materialization_source: bytes


@dataclass(frozen=True)
class Admission:
    stage: str
    subject: str
    receipt: bytes


@dataclass(frozen=True)
class CommitIntent:
    operation: str
    poll: str
    before_checkpoint: bytes
    candidate_checkpoint: bytes
    baseline_policy: str
    candidate_policy: str
    comparison_freeze: str


@dataclass(frozen=True)
class CommitReceipt:
    operation: str
    state: str
    before_checkpoint: bytes
    after_checkpoint: bytes
    candidate_policy: str
    receipt: bytes
    readback: bytes


class PollBlocked(Exception):
    def __init__(self, state, reason, evidence=b""):
        if state not in BLOCKED:
            raise ValueError("explicit non-success state required")
        if type(reason) is not str or len(reason) > 4096:
            raise ValueError("bounded blocking reason required")
        if type(evidence) is not bytes or len(evidence) > 65536:
            raise ValueError("bounded original blocking evidence required")
        self.state, self.reason, self.evidence = state, reason, evidence
        super().__init__(reason)


class Boundary:
    """Trusted integration port; raw JSON cannot substitute for this verifier.

    Each method is read-only verification, with no model or solver execution.
    A successful method must verify the full supplied source bodies and
    current baseline, using the real producer/owner protocol. It must reject
    unknown fees needed by the declared net objective, incomplete simultaneous coverage, infeasible line segments
    or insufficient reserved evaluation budget. Admission is its verified
    receipt, not a capability minted by the numerical adapter.
    """
    def admit_poll(self, binding, request, accuracy):
        raise PollBlocked("INCOMPLETE", "physical/proof boundary is not bound")

    def admit_direction(self, binding, intent, original_attempt, observation, adapter, journal):
        raise PollBlocked("INCOMPLETE", "direction provenance is not bound")

    def close_unsuccessful(self, binding, direction_receipts):
        raise PollBlocked("INCOMPLETE", "current full-menu verification is not bound")


class Owner:
    """An actual owner must perform CAS and validate its own complete readback.

    commit_once is called at most once for one operation. observe_original is
    read-only reconciliation of that exact operation, never a replacement CAS.
    No production implementation is included in this source-only controller.
    """
    def commit_once(self, intent):
        raise NotImplementedError("actual owner CAS is not bound")

    def observe_original(self, intent):
        raise NotImplementedError("original owner operation observation is not bound")


WIRE_DATACLASSES = (ProofSource, Accuracy, PollRequest, Observation,
                   Admission, CommitIntent, CommitReceipt)
