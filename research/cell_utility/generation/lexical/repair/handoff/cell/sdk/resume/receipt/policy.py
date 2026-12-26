"""A receipt belongs to one local mock service, with one chronological chain of effects."""
from dataclasses import dataclass
from enum import Enum

from ........data import require
from ...... import fit
from ...adapter import EXTRA, trial
from ...score import Site

RESET, RESTART = 7, 8


class Rule(Enum):
    STRICT = "strict"
    RECEIPT = "receipt"


class State(Enum):
    PROPOSED = "proposed"
    UNKNOWN = "unknown"
    CONFIRMED = "confirmed"


def operations(value, view):
    steps = tuple(i for i in range(9) if value & (1 << i))
    return steps + ((EXTRA,) if view.abroad and not view.preference else ())


def suffix(proposal, done, rule):
    """Only a completed, immediately preceding reset can explain a pending restart."""
    overlap = set(proposal) & set(done)
    if overlap:
        if not (rule == Rule.RECEIPT and done and done[-1] == RESET and overlap == {RESET}
                and proposal[:2] == (RESET, RESTART)):
            return None
        proposal = proposal[1:]
    joined = tuple(done)+tuple(proposal)
    if any(a >= b for a, b in zip(joined, joined[1:])):
        return None
    return proposal


@dataclass(frozen=True, repr=False)
class Checkpoint:
    user: object
    done: tuple
    state: State


class Prefix:
    def __init__(self, user):
        self.site = Site(user)
        self.done = ()

    def apply(self, slot):
        require(not self.done or self.done[-1] < slot, "one authorized prefix operation")
        self.site.change(slot)
        # Same-site synchronous return and protected-field check have already completed.
        self.done += (slot,)

    def checkpoint(self, state):
        return Checkpoint(self.site.user.copy(), self.done, state)


@dataclass(repr=False)
class Outcome:
    reason: str
    changes: tuple = ()
    user: object = None
    questions: int = 0
    checks: int = 0
    approvals: int = 0
    omitted: int = 0


class Recovery:
    """Host adapter for both a direct simulation and one real SDK interruption per step."""
    def __init__(self, source, checkpoint, rule):
        require(checkpoint.state in (State.PROPOSED, State.CONFIRMED), "no pending dispatch")
        self.source = source
        self.rule = rule
        self.prior = checkpoint.done
        self.site = Site(checkpoint.user)
        self.approved = None
        self.view = None
        self.done = []
        self.verified = False
        self.omitted = 0
        self.stop = None

    @property
    def revision(self):
        return self.source.revision

    @property
    def lock(self):
        return self.source.lock

    def ask(self):
        require(self.view is None, "once per new request")
        self.view = self.site.ask()
        return self.view

    def serve(self, answers, apply):
        status, raw = self.source.serve(answers, apply)
        require(status == "committed", "active independent model")
        if raw == (-1,):
            self.stop = "uncertain"
            return status, raw
        proposal = operations(raw[0], self.view)
        fresh = suffix(proposal, self.prior, self.rule)
        if fresh is None:
            self.stop = "conflict"
            return "blocked", None
        self.approved = fresh
        self.omitted = len(proposal)-len(fresh)
        return status, (sum(1 << i for i in fresh if i != EXTRA),)

    def change(self, slot):
        require(self.stop is None and self.approved is not None
                and self.approved[len(self.done)] == slot and slot not in self.prior
                and slot not in self.done and not self.verified, "approved fresh action only")
        self.site.change(slot)
        self.done.append(slot)

    def verify(self):
        require(self.stop is None and tuple(self.done) == self.approved and not self.verified,
                "exactly one check after completion")
        self.site.verify()
        self.verified = True

    def direct(self):
        # The explicit local fixture approves one diagnosis, each fresh slot, then one check.
        self.ask()
        self.serve([fit.encode(self.view.bits)], tuple)
        if self.approved is not None:
            for slot in self.approved:
                self.change(slot)
            self.verify()

    def outcome(self):
        require(self.verified != bool(self.stop), "completed or refused")
        return Outcome(self.stop or "done", tuple(self.done), self.site.user, self.view.count,
                       int(self.verified), 1+len(self.done)+int(self.verified), self.omitted)


async def run(source, checkpoint, rule, *, sdk=False):
    if checkpoint.state == State.UNKNOWN:
        return Outcome("no_receipt")
    cycle = Recovery(source, checkpoint, rule)
    if sdk:
        session = await trial(cycle, cycle, "full")
        result = cycle.outcome()
        require(result.approvals == session.stats["interruptions"] == session.stats["approved"]
                and session.stats["writes"] == len(result.changes)
                and session.stats["checks"] == result.checks
                and session.stats["questions"] == result.questions, "SDK reapproval")
        return result
    cycle.direct()
    return cycle.outcome()
