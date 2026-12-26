"""All application roles share the same prefix code. Each learning lease owns one separate table."""
from collections import Counter

from stream_owner import require
from ..allocation.policy import RULES
from ..causal.online import ALLOW, CHANNELS, losses
from .codec import consent, LABELS


class History:
    def __init__(self):
        self.books = {k: [[0, 0, 0] for _ in range(32)] for k in CHANNELS}
        self.retired = False
        self.work = Counter()

    def retire(self):
        require(not self.retired, "already withdrawn")
        self.books["revoke"] = None
        self.retired = True

    def masks(self):
        def choose(table):
            if table is None:
                return RULES["D"]
            return min(range(32), key=lambda i: (*table[i][::-1], i != RULES["D"], i))
        return [RULES[k] if k in RULES else choose(self.books[k]) for k in LABELS]

    def apply(self, seq, observed, flags):
        require(seq == self.work["batches"]+1, "out of order")
        for i in range(4, 8):
            require(flags[i] == consent(i, seq, self.retired), "incorrect consent")
        entries = losses(observed)
        for i in range(4, 8):
            if flags[i] == ALLOW:
                for point, delta in zip(self.books[LABELS[i]], entries, strict=True):
                    for j, v in enumerate(delta):
                        point[j] += v
                self.work[LABELS[i]] += 1
        self.work["batches"] += 1

    def choice(self, state):
        require(type(state) is int and 0 <= state < 5, "prefix")
        return bytes([sum(((mask >> state) & 1) << i for i, mask in enumerate(self.masks()))])
