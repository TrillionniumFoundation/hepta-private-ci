"""Register each current demand on the independent process clock before proposing."""
from itertools import permutations

from stream_owner import require
from ..probes.worker import BudgetArm


ORDERS = tuple(permutations((3, 5, 12)))


class Mixed(BudgetArm):
    def arm(self, fields):
        if not self.seen:
            self.schedule = self.delay
        if self.schedule in range(len(ORDERS)):
            self.delay = ORDERS[self.schedule][(len(self.seen) % 6)//2]
        else:
            require(self.schedule == 99, "invalid schedule")
            self.delay = 80  # Permission controls on the small matrix only.
        return super().arm(fields)


def listen(read, write):
    from ..resident import worker
    original = worker.Arm
    worker.Arm = Mixed
    try:
        worker.listen(read, write)
    finally:
        worker.Arm = original
