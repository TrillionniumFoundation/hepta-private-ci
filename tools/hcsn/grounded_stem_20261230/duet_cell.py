"""Finite semantic gate and serial offline delivery. No external action capability."""
from dataclasses import dataclass
from functools import lru_cache
from hia_action import choose_receipt

# -2 denotes absent. -1 denotes present but rejected by the reader.
MISSING = -2
ABSTAIN = -1
DOMAIN = tuple(range(MISSING, 10))
GATES = ("both", "image", "sound", "fallback", "never")


@lru_cache(None)
def joint(i, a):
    # Both required, same digit, exactly one eligible row.
    rows = [[int(i == k), int(a == k)] for k in range(10)]
    r = choose_receipt(rows, [1, 1], 2, 1)
    expected = i if i == a and i >= 0 else ABSTAIN
    if r["values"][0] != expected:
        raise ArithmeticError("HIA decision")
    return expected, r["input_sha256"], r["program_sha256"]


def decide(i, a, gate="both"):
    if (type(i) is not int or type(a) is not int or
            i not in DOMAIN or a not in DOMAIN or gate not in GATES):
        raise ValueError("invalid observation")
    if gate == "never":
        return ABSTAIN
    if gate == "image" or (gate == "fallback" and a == MISSING):
        return max(ABSTAIN, i)
    if gate == "sound" or (gate == "fallback" and i == MISSING):
        return max(ABSTAIN, a)
    return joint(i, a)[0]


@dataclass(frozen=True)
class Snapshot:
    number: int
    image: int
    sound: int


class Trial:
    """One caller, strictly increasing revisions. No durable/distributed guarantee."""
    def __init__(self, gate="both"):
        self.gate = gate
        self.latest = 0
        self.pending = None
        self.released = []

    @staticmethod
    def check(number):
        if type(number) is not int or number <= 0:
            raise ValueError("revision")

    def stage(self, frame):
        self.check(frame.number)
        if frame.number <= self.latest:
            return ABSTAIN
        self.latest, self.pending = frame.number, None
        answer = decide(frame.image, frame.sound, self.gate)
        if answer >= 0:
            self.pending = (frame, answer)
        return answer

    def revoke(self, number):
        self.check(number)
        if number < self.latest:
            return False
        hit = self.pending is not None and self.latest == number
        self.latest, self.pending = number, None
        return hit

    def deliver(self, actual, confirmed):
        self.check(actual.number)
        if actual.number < self.latest:
            return ABSTAIN
        before = self.pending
        self.latest, self.pending = actual.number, None
        if (before is None or confirmed is not True or before[0] != actual or
                type(actual.image) is not int or type(actual.sound) is not int):
            return ABSTAIN
        self.released.append(before[1])
        return before[1]


def exercise(gate, i, a):
    """Exhaust the listed cancellation schedules for one pair of reader values."""
    v = Snapshot(2, i, a)
    newer = Snapshot(3, i, a)
    changed = Snapshot(2, (i+1)%10, a)
    if changed == v:
        raise ArithmeticError("identical perturbation")
    z = decide(i, a, gate)
    x = Trial(gate)
    if x.stage(v) != z or x.deliver(v, True) != z or x.deliver(v, True) != -1:
        raise ArithmeticError("ordinary delivery")
    if x.revoke(2) or x.released != ([z] if z >= 0 else []):
        raise ArithmeticError("late cancellation")
    x = Trial(gate)
    x.revoke(2)
    if x.stage(v) != -1 or x.deliver(v, True) != -1:
        raise ArithmeticError("pre-revoked")
    x = Trial(gate)
    x.stage(v)
    if x.revoke(2) != (z >= 0) or x.deliver(v, True) != -1:
        raise ArithmeticError("withdrawal")
    for actual, confirmed in ((v, False), (changed, True), (newer, True)):
        x = Trial(gate)
        x.stage(v)
        if x.deliver(actual, confirmed) != -1 or x.deliver(v, True) != -1:
            raise ArithmeticError("missing confirmation or changed revision")
    x = Trial(gate)
    x.stage(v)
    x.stage(newer)
    if x.deliver(v, True) != -1 or x.revoke(2) or x.deliver(newer, True) != z:
        raise ArithmeticError("stale revision")
    return z
