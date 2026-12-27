"""Time the actual B transactions, leaving all paid work on the original path."""
from time import monotonic_ns as now
from time import process_time_ns

from atomic_abstain import AtomicAbstain
from deferred_check import wire
from scale_audit import check
from settle_group import Group
from settle_timing import usage

ARMS = ("double","single")


class Measured:
    def __init__(self,db):
        self.db = db
        self.spans = []

    def __getattr__(self,key):
        return getattr(self.db,key)

    def commit(self):
        start = now()
        self.db.commit()
        self.spans.append(now()-start)


class Timing:
    def __init__(self,folder,pin,reader):
        super().__init__(folder,pin,reader)
        check(self.db.execute("PRAGMA synchronous").fetchone()==(2,))
        check(self.db.execute("PRAGMA journal_mode").fetchone()==("delete",))
        self.arm = folder.parents[2].name
        check(self.arm in ARMS)
        self.path = folder.parent/"service_commits"
        self.rows = []
        self.db = Measured(self.db)

    def settle(self,slot,actions):
        check(len(self.rows)==slot and slot<8)
        start = len(self.db.spans)
        before = usage()
        cpu = process_time_ns()
        begin = now()
        result = super().settle(slot,actions)
        end = now()
        used = process_time_ns()-cpu
        after = usage()
        timers = self.db.spans[start:]
        paid = sum(int(s.endswith(" read")) for s in actions)
        check(paid in (0,5))
        check(len(timers)==(1 if not paid and self.arm=="single" else 2))
        self.rows.append([slot,paid,end-begin,used,after["usage_usec"]-before["usage_usec"],
                          after["throttled_usec"]-before["throttled_usec"],timers])
        return result

    def close(self):
        super().close()
        with self.path.open("xb") as fp:
            fp.write(wire(dict(arm=self.arm,rows=self.rows)))


class Original(Timing,Group):
    pass


class Combined(Timing,AtomicAbstain):
    pass


def select(root):
    arm = root.parents[1].name
    check(arm in ARMS and root.parent.name=="B")
    return Original if arm=="double" else Combined
