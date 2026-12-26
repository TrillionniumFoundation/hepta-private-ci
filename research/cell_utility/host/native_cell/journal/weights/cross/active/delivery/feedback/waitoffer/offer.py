"""Schedule by the three current confirmed events only. Never read a service outcome here."""
from time import monotonic_ns, sleep

from stream_owner import require
from ..option.audit import INDICES, split
from ..option.ordinary import ordinary
from ..policy import restrict


FAILURES = ("deny", "cancel", "expiry", "missing")
ARMS = ("base", "paid", "same", "wait", "free", *FAILURES)


def select(arm, plan, evidence):
    require(arm in ARMS and len(evidence) == 3, "three approved examples")
    state, group = plan.start, INDICES
    for i, (x, label) in enumerate(evidence):
        require(x == plan.inputs[i] and plan.select("option", i, state, 0) is None,
                "unexpected prefix")
        state = restrict(state, x, label)
        group = split(group, x)[label]
    if arm == "base":
        return None, None
    start = 3
    if arm != "free":
        for j in range(3, len(plan.inputs)):
            q = plan.select("option", j, state, 0)
            if q is None:
                continue
            if arm == "paid":
                return j, q
            if arm == "same":
                return j, None
            start = j
            break
        else:
            return None, None
    gains = {j: ordinary(plan.inputs, group, j) for j in range(start, len(plan.inputs))}
    slot = max(gains, key=gains.get)
    if arm == "free" and not gains[slot]:
        return None, None
    return slot, None


class Approval:
    """The temporary terminal grant and the long-lived source are distinct."""
    def __init__(self, kind, retire, stats, *, serve=False):
        require(kind in ("idle", "prefix", "extra", *FAILURES), "invalid scope")
        self.kind, self.retire, self.stats, self.serve = kind, retire, stats, serve
        self.started = False
        self.deadline = None

    def __call__(self, stage, count):
        stats = self.stats
        stats.update({stage+"_checks": 1})
        if stage in ("serve", "tool"):
            return self.serve is True
        if stage == "observe":
            if self.kind in ("idle", "missing"):
                return False
            stats.update(applications=1)
            return self.kind != "deny"
        require(self.kind in ("prefix", "extra", "cancel", "expiry"), "out of scope")
        if stage == "begin":
            require(not self.started, "second enrollment")
            self.retire()
            self.started = True
            if self.kind == "expiry":
                # Only acquisition of the terminal result has this short window.
                self.deadline = monotonic_ns()+3_000_000
            return True
        require(self.started, "inactive")
        if stage == "item":
            return self.kind != "cancel" or count < 2
        require(stage == "terminal" and self.kind != "cancel", "unexpected result")
        if self.kind != "expiry":
            return True
        begin = monotonic_ns()
        while (left := self.deadline-monotonic_ns()) > 0:
            sleep(left/1_000_000_000)
        now = monotonic_ns()
        stats.update(deadline_wait_ns=now-begin, late_ns=now-self.deadline)
        return now < self.deadline
