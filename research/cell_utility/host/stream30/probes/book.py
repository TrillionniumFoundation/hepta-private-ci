"""Use one authorization-bound balance for methods and another for preview scans."""
from ..credit.ledger import Choice
from ..redemption.receipt import UsedBook, Verified


PATHS = "GZUFTLPNA"
SOFT = "TPA"
BOUNDED = "FTPA"
RESERVE = 2


def policy(mode):
    if mode not in tuple(PATHS[1:]):
        raise ValueError("mode")
    return "R" if mode in "NA" else ("Z" if mode == "Z" else "U")


class Probes(UsedBook):
    def __init__(self, mode):
        super().__init__(policy(mode))
        self.trial = mode
        self.left = RESERVE

    def choose(self, entry):
        if type(entry) is not int or not 0 <= entry < 6:
            raise ValueError("entry")
        if self.locked or self.trial in BOUNDED and not self.left:
            # Keep the actual entry for ordinary permitted feedback. No method is borrowed.
            r = self.recent.get(entry)
            q = None if r is None else (self.basis[entry]+self.shift) % 6
            choice = Choice(None, r, q, False, False)
            self.issued[len(self.issued)] = entry, choice
            return choice
        choice = super().choose(entry)
        if choice.offer is not None and self.trial in BOUNDED:
            self.left -= 1
        return choice

    def settle(self, index, method, used):
        # Super rejects unissued, mismatched and repeated receipts before a refund.
        if type(method) is not int or method not in range(6):
            raise ValueError("unknown method")
        super().settle(index, method, used)
        if self.trial in SOFT and used:
            self.left += 1
            assert self.left <= RESERVE

    def discard(self):
        super().discard()
        self.left = 0


class Inbox(Verified):
    def __init__(self, mode, ticket):
        super().__init__(policy(mode), ticket)
        self.trial = mode

    def epoch(self, version):
        super().epoch(version)
        self.book = Probes(self.trial)
