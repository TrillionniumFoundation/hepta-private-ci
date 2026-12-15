"""Worst-case loss reservation when only the executed program's return is known.

Capacity is checked before drawing an arm. Replacing a rejected child arm with a
parent arm would change the assignment law used by the randomized evaluation.
"""
from fractions import Fraction as F

from protocol import number


class Reserve:
    def __init__(self, budget, low, high, overhead=F(0)):
        self.low, self.high = number(low), number(high)
        self.width = self.high-self.low
        self.budget, self.overhead = number(budget), number(overhead)
        if self.width <= 0 or self.budget < 0 or self.overhead < 0:
            raise ValueError("invalid declared range, budget or overhead")
        self.free = self.budget
        self.rows = {}

    def available(self):
        return self.free >= self.width+self.overhead

    def reserve(self, key):
        if not isinstance(key, str) or not key:
            raise ValueError("missing trial identity")
        if key in self.rows:
            return False
        if not self.available():
            raise ValueError("stop before drawing the next assignment coin")
        self.free -= self.width+self.overhead
        self.rows[key] = dict(arm=None, actual=None, worst=self.width)
        self.check()
        return True

    def assign(self, key, arm):
        if key not in self.rows or type(arm) is not int or arm not in (0, 1):
            raise ValueError("invalid reserved assignment")
        row = self.rows[key]
        if row["arm"] is not None:
            if row["arm"] != arm:
                raise ValueError("assignment cannot be changed")
            return False
        row["arm"] = arm
        if arm == 0:
            row["worst"] = F(0)
            self.free += self.width
        self.check()
        return True

    def settle(self, key, utility):
        if key not in self.rows or self.rows[key]["arm"] is None:
            raise ValueError("outcome has no assigned dispatch")
        u = number(utility)
        if not self.low <= u <= self.high:
            raise ValueError("return is outside the declared whole-episode range")
        row = self.rows[key]
        if row["actual"] is not None:
            if row["actual"] != u:
                raise ValueError("terminal return conflicts with the first result")
            return False
        row["actual"] = u
        if row["arm"]:
            refund = u-self.low
            row["worst"] -= refund
            self.free += refund
        self.check()
        return True

    def check(self):
        spent = len(self.rows)*self.overhead + sum((r["worst"] for r in self.rows.values()), F(0))
        assert self.free == self.budget-spent >= 0
        assert all(0 <= r["worst"] <= self.width for r in self.rows.values())
        return -spent
