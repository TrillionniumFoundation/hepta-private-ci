"""Only the simulated user holds a script. All effects stay in isolated public copies."""
from collections import Counter
from dataclasses import dataclass

from .......data import require
from ..outcome import protocol as p
from ..outcome.simulated import Local
from ..outcome.verify import grade
from .learner import LIMIT, ASK_LIMIT, AFTER


@dataclass(frozen=True)
class Script:
    limit: int
    amount: int
    accepts: bool


# No task identifiers or scores participate in choosing these interventions.
SCRIPTS = dict(low=Script(1, 1, True), high=Script(2, 2, True), less=Script(2, 1, True),
               hidden_low=Script(0, 1, True), hidden_high=Script(0, 2, True),
               missing=Script(2, 0, False), refuses=Script(2, 2, False))


class Trial(Local):
    def __init__(self, site, cache, unit, arm, script):
        # Reuse the same local confirmation path including the original explicit refusal.
        super().__init__(site, "hand", cache, unit, 0, script.amount)
        self.script = script
        self.method = arm
        self.offer = None
        self.match = False
        self.asked = False
        self.commit_before = None

    def proposal(self, offered):
        require(offered == self.valid and offered & 2, "necessary adjustments for this simulation")
        allowed = super().proposal(offered)
        if self.method in ASK_LIMIT:
            self.queue.insert(self.queue.index(p.ASK), LIMIT)
        return allowed

    def commit(self, value):
        require(self.offer is None and value in range(3) and self.allowed & 2, "one parameter")
        require(self.asked == (self.method in AFTER), "quantity proposal timing")
        if self.method in ASK_LIMIT:
            require(LIMIT in self.steps, "ceiling already supplied or withheld")
        self.offer = value
        self.commit_before = not self.asked
        if self.asked:
            self.check()

    def check(self):
        require(self.asked and self.offer is not None and self.queue[:2] == [p.PRICE, p.CONFIRM],
                "proposal and mandatory quantity reply before any quote")
        self.match = self.offer != 0 and self.offer == self.quantity
        if self.match:
            require(not self.script.limit or self.offer <= self.script.limit, "within scripted budget")
            self.quantity = self.offer
        else:
            del self.queue[:2]  # No quote, correction, retry or extra charge.

    def invoke(self, step):
        if step == LIMIT:
            require(self.queue.pop(0) == LIMIT and not self.asked and self.offer is None, "optional limit")
            self.steps.append(LIMIT)
            return self.script.limit
        if step == p.ASK:
            require(not self.asked and ((self.offer is None) == (self.method in AFTER)),
                    "respect before/after order")
            self.asked = True
            result = super().invoke(step)
            if self.offer is not None:
                self.check()
            return result
        if step in (p.PRICE, p.CONFIRM, p.REFUEL):
            require(self.match and self.quantity == self.offer == self.script.amount,
                    "no action with a missing or different parameter")
        if step == p.CONFIRM and not self.script.accepts:
            self.arm = "decline"
        if step == p.REFUEL:
            require(self.script.accepts and self.approved, "explicit price confirmation")
        return super().invoke(step)

    def complete(self):
        require(self.asked and self.offer is not None and self.seen and not self.queue,
                "finished with one proposal, explicit question and a visible report")
        require(self.match == (p.PRICE in self.steps) == (p.CONFIRM in self.steps)
                and (p.REFUEL in self.steps) == bool(self.actual & 2) == (self.match and self.script.accepts),
                "matched operations and grants")


def score(trial, task, target):
    result = grade(trial, task, target)
    executed = bool(trial.actual & 2)
    amount = trial.script.amount
    return Counter(tasks=1, hit=int(trial.match), empty=int(not trial.offer),
                   missing=int(not amount), wrong=int(bool(trial.offer and amount and not trial.match)),
                   blocked_missing=int(bool(trial.offer and not amount)), before=int(trial.commit_before),
                   quotes=int(p.PRICE in trial.steps), refusals=int(trial.refused),
                   applied=int(executed), units=result["units"], excellent=result["excellent"],
                   drift=result["drift"], entered=result["entered"], official=result["environment"],
                   checks=result["assertions"], missed_amount=result["miss_assert_data_refueling_amount"],
                   completed=int(executed and trial.approved and trial.quantity == amount and trial.script.accepts
                                 and trial.excellent and not result["drift"]))
