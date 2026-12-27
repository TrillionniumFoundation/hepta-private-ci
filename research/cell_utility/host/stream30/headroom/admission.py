"""The method policy receives only whether the scheduled request can use a preview."""
from time import perf_counter_ns as now

from ..credit.ledger import Choice
from ..probes.book import Inbox, Probes
from ..probes.worker import FLOOR_NS


RULES = dict(G="G", Z="Z", P="P", L="L", H="P", O="L", F="P", V="L",
             A="A", D="A", N="N")
ACTUAL = "HODN"
NOMINAL = "FV"


class Window:
    """Owner retains meter readings for a post-run audit, never gives them to the predictor."""
    def __init__(self, path):
        self.path = path
        self.grant = None
        self.rows = []

    def attach(self, ticket, start, due, *, schedule):
        if type(schedule) is not bool or not start < due < ticket.until:
            raise ValueError("invalid owner schedule")
        self.grant = ticket if schedule else None
        # Metering permission is distinct from permission to optimize the next issue.
        self.rows.append([start, due, ticket.until, None, None])

    def remove(self):
        self.grant = None

    def allowed(self, ticket):
        if self.path not in ACTUAL+NOMINAL:
            return True
        if (self.grant is None or type(self.grant) is not type(ticket) or self.grant != ticket or
                ticket.observe is not True or ticket.service is not True):
            return False
        stamp = now()
        if stamp >= ticket.until:
            return False
        start, due, until, prior, _ = self.rows[-1]
        if prior is not None or ticket.until != until or stamp < start:
            raise PermissionError("invalid or repeated time query")
        admit = (due-start > 3_000_000 if self.path in NOMINAL
                 else min(due, until)-stamp >= FLOOR_NS)
        self.rows[-1][3:] = stamp, admit
        return admit


class Book(Probes):
    def __init__(self, path, permit):
        super().__init__(RULES[path])
        self.permit = permit

    def choose(self, entry):
        if type(entry) is not int or entry not in range(6):
            raise ValueError("entry")
        if not self.locked and entry in self.recent and not self.permit():
            r = self.recent[entry]
            q = (self.basis[entry]+self.shift) % 6
            choice = Choice(None, r, q, False, False)
            self.issued[len(self.issued)] = entry, choice
            return choice
        return super().choose(entry)


class Clocked(Inbox):
    def __init__(self, path, ticket, window):
        super().__init__(RULES[path], ticket)
        self.path, self.window = path, window

    def epoch(self, version):
        super().epoch(version)
        self.book = Book(self.path, lambda: self.window.allowed(self.ticket()))
