"""New query only; the pre-existing Controller still owns each transaction."""
from collections import Counter, defaultdict
from time import perf_counter_ns as clock

from host import LEARN, SHADOW
from stream_owner import opaque, require
from ..ledger import Ledger


def levels(size):
    return "0" if not size else "1-4" if size <= 4 else "5-8" if size <= 8 else "9+"


def matched(owner, grants):
    if not grants:
        return
    rows = ",".join("(?,?,?)" for _ in grants)
    params = [opaque(value) for grant in grants for value in grant]
    params.extend((LEARN, owner.endpoint.policy))
    count, = owner.db.execute(
        "WITH requested(src,lease,cell) AS (VALUES "+rows+") "
        "SELECT COUNT(*) FROM requested r "
        "JOIN leases l ON l.id=r.lease AND l.source=r.src AND l.purpose=? "
        "JOIN adapter_consent a ON a.id=r.lease AND a.policy=? "
        "JOIN cell_approval c ON c.id=r.cell AND c.lease=r.lease", params).fetchone()
    if count != len(grants):
        raise PermissionError("missing active learning approval")


class Timed(Ledger):
    def __init__(self, host, worker, binary, method, *, approved=False):
        require(method in ("row", "join"), "select a method")
        self.method = method
        self.elapsed = defaultdict(Counter)
        super().__init__(host, worker, binary, "vote", approved=approved)

    def verify(self, method, snapshot=None):
        require(self.db.in_transaction, "use the current controller transaction")
        if method == "row":
            return super()._valid(snapshot)
        require(method == "join", "unknown method")
        self._authorize(self.reader, SHADOW)
        if snapshot is not None:
            require(snapshot.bundle.stamp.generation == 1+self._epoch()
                    and self.pin == snapshot.bundle.pin, "retired readout")
        matched(self, tuple(self.grants.values()))

    def _valid(self, snapshot=None):
        t = clock()
        self.verify(self.method, snapshot)
        ns = clock()-t
        self.elapsed[levels(len(self.grants))].update(n=1, ns=ns, grants=len(self.grants))

    def check(self, snapshot):
        t = clock()
        super().check(snapshot)
        self.elapsed["transactions"].update(n=1, ns=clock()-t)
