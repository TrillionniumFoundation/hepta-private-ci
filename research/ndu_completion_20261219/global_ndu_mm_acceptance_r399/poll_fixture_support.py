"""Synthetic exact finite-law and in-memory CAS fixtures, never a physical owner."""
from dataclasses import replace
from fractions import Fraction as F
from hashlib import sha256
import json

from cell_global_mm_adapter import Parameters
from cell_terminal_law import (CommonContract, CostMode, EvaluationError, FrozenLaw,
                               ObjectiveFamily, TerminalAtom)
from coordinate_poll import CoordinatePoll
from poll_protocol import (ACCURACY_ROLES, BASE_ROLES, Accuracy, Admission, Boundary,
                           CommitReceipt, Observation, Owner, PollBlocked,
                           PollRequest, ProofSource)


class MemorySink:
    def __init__(self, fail_kind=None):
        self.rows, self.fail_kind = [], fail_kind

    def append_once(self, index, event_id, raw):
        assert index == len(self.rows) and sha256(raw).hexdigest() == event_id
        if json.loads(raw)["kind"] == self.fail_kind:
            raise OSError("injected event retention failure: " + self.fail_kind)
        self.rows.append(raw)
        return ("synthetic-retained:" + event_id).encode()


def sources(roles):
    return tuple(ProofSource(role, ("SYNTHETIC_ONLY:" + role +
                 ":explicit exact polynomial fixture; no physical provenance").encode())
                 for role in roles)


def law(x, shape, version):
    value = -F(1) + x[0] if shape == "linear" else -F(1) - sum(t * t for t in x)
    contract = CommonContract(ObjectiveFamily.GLOBAL_TERMINAL_NDU,
                              CostMode.SUBTRACT_DECLARED_FEES,
                              b"one fixed synthetic input with count one",
                              ("Y=-1+x0" if shape == "linear" else "Y=-1-sum(xj^2)").encode(),
                              b"one declared exact zero fixture fee", b"one dimensionless unit",
                              ("fixture_fee",), (F(-4), F(4)))
    declaration = json.dumps({"version": version, "coordinates": [str(t) for t in x]},
                             sort_keys=True).encode()
    return FrozenLaw(contract, version, declaration, b"exact polynomial evaluation fixture",
                     (TerminalAtom("one", 1, value, (F(0),)),),
                     EvaluationError("declared_finite_objective", F(0), b"exact single atom"))


class SyntheticBoundary(Boundary):
    """A protocol test double, including intentionally weak supplied proofs.

    The controller's mechanical guards must still reject inconsistent numerical
    claims. This class does not authenticate documents or bind a real owner.
    """
    def __init__(self, stale_close=False):
        self.stale_close, self.calls = stale_close, []

    def admit_poll(self, binding, request, accuracy):
        self.calls.append(("poll", binding))
        return Admission("poll", binding, b"SYNTHETIC: bounded full-menu reservation")

    def admit_direction(self, binding, intent, original_attempt, observation, adapter, journal):
        self.calls.append(("direction", intent["identity"]))
        return Admission("direction", intent["identity"], b"SYNTHETIC: test-only source admission")

    def close_unsuccessful(self, binding, direction_receipts):
        self.calls.append(("unsuccessful", binding))
        if self.stale_close:
            raise PollBlocked("STALE", "synthetic old checkpoint changed", b"synthetic changed owner")
        return Admission("unsuccessful", binding, b"SYNTHETIC: all original receipts retained")


class MemoryOwner(Owner):
    def __init__(self, checkpoint, unknown_after_cas=False, wrong_receipt=False):
        self.current, self.unknown_after_cas = checkpoint, unknown_after_cas
        self.wrong_receipt = wrong_receipt
        self.commits, self.reads, self.saved = 0, 0, None

    def commit_once(self, intent):
        self.commits += 1
        assert self.commits == 1
        if self.current != intent.before_checkpoint:
            return CommitReceipt(intent.operation, "STALE", intent.before_checkpoint,
                                 self.current, intent.candidate_policy, b"synthetic CAS stale", b"")
        self.current = intent.candidate_checkpoint
        self.saved = CommitReceipt(intent.operation, "COMMITTED", intent.before_checkpoint,
                                   self.current, intent.candidate_policy,
                                   b"synthetic CAS succeeded", b"synthetic complete current readback")
        if self.unknown_after_cas:
            return replace(self.saved, state="UNKNOWN", readback=b"")
        if self.wrong_receipt:
            return replace(self.saved, after_checkpoint=b"unrelated checkpoint")
        return self.saved

    def observe_original(self, intent):
        self.reads += 1
        assert self.saved.operation == intent.operation
        return self.saved


def fixture(dimension=1, shape="quadratic", accuracy=True, **changes):
    x = tuple(F(0) for _ in range(dimension))
    base = law(x, shape, "old")
    alpha, tau = changes.pop("alpha", F(1, 4)), changes.pop("tau", F(1))
    params = Parameters(F(0), F(1), F(-1), F(1), (F(1), F(1)), tau * alpha * alpha)
    request = PollRequest("fixed-fixture", base.policy_declaration,
                          b"synthetic fixed orthonormal coordinate axes", x, base, params,
                          alpha, tau, F(1, 2), F(1, 1024), F(0),
                          "fixed_policy_value_search_costs_separate", sources(BASE_ROLES))
    request = replace(request, **changes)
    proof = Accuracy(F(0), F(0), F(0), F(0) if shape == "linear" else F(2),
                     sources(ACCURACY_ROLES)) if accuracy else None
    return request, proof, shape


def start(case=None, boundary=None, sink=None):
    request, proof, shape = case or fixture()
    journal = {}
    poll = CoordinatePoll(request, proof, boundary or SyntheticBoundary(), sink or MemorySink(), journal)
    return poll, journal, shape


def observation(poll, shape, **changes):
    intent = poll.next_intent()
    poll.begin_attempt(("synthetic-original-attempt:" + str(intent["index"])).encode())
    candidate = law(intent["coordinates"], shape, "direction-" + str(intent["index"]))
    gap = poll.request.parameters.beta / (2 * poll.request.parameters.scale) * (
        candidate.atoms[0].terminal - poll.request.parameters.eta) ** 2
    row = Observation(poll.attempt, candidate.policy_declaration, intent["coordinates"], candidate, gap, F(0),
                      b"synthetic exact constant-atom gap and zero debit",
                      b"synthetic exact rational coordinate materialization")
    return replace(row, **changes)


def return_menu(poll, shape, transform=lambda value: value):
    while poll.state == "POLLING":
        poll.observe(transform(observation(poll, shape)))
    return poll.snapshot()


def entered(journal):
    return sum(int(row["adapter_entered"]) for row in journal["steps"])
