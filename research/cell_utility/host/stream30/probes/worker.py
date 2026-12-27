"""Request-local controls for the independent resident service, plus metered scan counts."""
from time import perf_counter_ns as now

from stream_owner import require
from ..resident.worker import Arm as Resident
from .book import PATHS


FLOOR_NS = 1_500_000


class BudgetArm(Resident):
    def __init__(self, source, batch, kind, folder, args):
        code, delay, rights, registration = args
        require(code in tuple(PATHS), "path")
        self.guarded = code in "LPNA"
        self.proofs = []
        self.floor_check = None
        super().__init__(source, batch, kind, folder,
                         ["G" if code == "G" else "Q", delay, rights, registration])

    def preview(self, key, until, due):
        # The request and its label are unavailable here. No data access when time is too short.
        room = min(due, until)-now()
        refuse = self.guarded and room < FLOOR_NS
        self.floor_check = (room, refuse)
        if refuse:
            return 0, 0, 0
        return super().preview(key, until, due)

    def retire(self):
        if self.ticket is None:
            return super().retire()
        before = self.tally["vectors"]
        super().retire()
        extra = self.tally["vectors"]-before
        room, refused = self.floor_check or (None, False)
        require(extra in (0, 1) and (not extra or room is not None and not refused),
                "overbooked preview")
        self.proofs.append([extra, room, int(refused)])
        self.floor_check = None

    def end(self):
        counts, used = super().end()
        counts["proofs"] = self.proofs
        return counts, used


def listen(read, write):
    # This is the newly started isolated child process. Keep the original wire and service loop.
    from ..resident import worker
    assert worker.Arm is Resident
    worker.Arm = BudgetArm
    try:
        worker.listen(read, write)
    finally:
        worker.Arm = Resident
