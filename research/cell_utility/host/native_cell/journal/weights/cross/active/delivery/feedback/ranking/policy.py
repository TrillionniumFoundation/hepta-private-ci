"""No action selection, losses are the actual new payload sizes per accepted trial."""
from stream_owner import require
from ..allocation.policy import RULES
from ..solo.engine import Choice
from ..ordered.codec import body, rank


ARMS = ("A", "P", "D", "F", "G", "V", "R", "X")
ONLINE = ("G", "V", "R", "X")


def alias(k):
    require(k in ARMS, "ranking arm")
    return k if k in RULES else "Xc" if k == "X" else "Fc"


def candidates(k):
    require(k in ONLINE, "no cumulative price")
    first = (9,) if k == "V" else (31, 11)
    return first if k == "R" else first+tuple(v for v in range(32) if v not in first)


class Policy(Choice):
    def __init__(self, case, k):
        super().__init__(alias(k))
        self.case, self.arm = case, k
        self.bills = dict.fromkeys(candidates(k), 0) if k in ONLINE else None

    def mask(self):
        if self.bills is None:
            return super().mask()
        return min(self.bills, key=self.bills.get)

    def accept(self, seq, records, status):
        if self.bills is None or status:
            return super().accept(seq, records, status)
        require(seq == self.n+1 and self.history is not None, "invalid delivery")
        s = sum(1+len(w) for w in records)
        for i in self.bills:
            self.bills[i] += len(body(self.case, rank(records, i), s))
        self.learned += 1
        self.n += 1

    def retire(self):
        super().retire()
        self.bills = None
