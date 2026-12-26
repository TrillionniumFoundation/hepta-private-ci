"""One authorized mask for each independent application, recomputed from accepted packets only."""
from stream_owner import require
from ..allocation.policy import Moments, RULES


class Choice:
    def __init__(self, kind):
        self.kind = kind
        self.retired = False
        self.history = Moments() if kind not in RULES else None
        self.n = 0
        self.learned = 0

    def mask(self):
        if self.history is None:
            return RULES.get(self.kind, RULES["D"])
        fields = self.history.metrics()
        return min(range(32), key=lambda i: (*fields[i][::-1], i != RULES["D"], i))

    def retire(self):
        require(not self.retired and self.kind.startswith("X"), "retirement")
        self.retired, self.history = True, None

    def accept(self, seq, records, status):
        require(seq == self.n+1 and status in range(4), "out of order")
        require((status == 3) == (self.history is None), "status and grant disagree")
        if status == 0:
            self.history.absorb(records)
            self.learned += 1
        self.n += 1
