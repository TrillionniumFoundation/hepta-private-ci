"""One-version decision book. No clock, batch, schedule, labels or future inputs at choose()."""
from typing import NamedTuple


class Choice(NamedTuple):
    offer: int | None
    local: int | None
    cross: int | None
    borrowed: bool
    blocked: bool


class Book:
    def __init__(self, mode):
        if mode not in ("Z", "R", "Q", "K", "S", "B"):
            raise ValueError("policy")
        self.mode = mode
        self.issued = {}
        self.known = {}
        self.credits = 1
        self.locked = False
        self.rebuild()

    def discard(self):
        self.issued.clear()
        self.known.clear()
        self.credits = 0
        self.locked = True
        self.rebuild()

    def rebuild(self):
        self.basis, self.recent = {}, {}
        self.shift, self.halt = 0, False
        moved = False
        for index in sorted(self.known):
            entry = self.issued[index][0]
            method = self.known[index]
            if entry in self.basis:
                value = (method-self.basis[entry]) % 6
                self.halt |= moved and self.shift != value
                self.shift = value
                moved = True
            else:
                self.basis[entry] = method
            self.recent[entry] = method

    def choose(self, entry):
        if type(entry) is not int or not 0 <= entry < 6:
            raise ValueError("entry")
        r = self.recent.get(entry)
        q = None if r is None else (self.basis[entry]+self.shift) % 6
        gate = self.mode in ("S", "B")
        blocked = gate and q != r and (self.credits == 0 or self.locked)
        borrow = gate and q != r and not blocked
        if borrow:
            self.credits -= 1
        if self.mode == "Z":
            method = None
        elif self.mode == "R" or blocked or self.locked or (self.mode == "K" and self.halt):
            method = r
        else:
            method = q
        choice = Choice(method, r, q, borrow, blocked)
        self.issued[len(self.issued)] = entry, choice
        return choice

    def release(self, index, method):
        if (type(index) is not int or index not in self.issued or index in self.known or
                type(method) is not int or not 0 <= method < 6):
            raise ValueError("unmatched confirmation")
        _, fixed = self.issued[index]
        if fixed.borrowed:
            loss = int(method == fixed.local)-int(method == fixed.offer)
            self.credits += 1-loss
            if self.mode == "S":
                self.credits = min(1, self.credits)
        self.known[index] = method
        self.rebuild()


def learning(index):
    # Explicit permission for feedback is separate from authority to serve.
    return index % 12 != 9
