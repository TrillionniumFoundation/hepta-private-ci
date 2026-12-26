"""One local SDK observation, an atomic learning receipt, and a native readout."""
from collections import Counter
from secrets import token_hex
from time import perf_counter_ns as clock

from stream_owner import require
from ..reconcile.client import Local, recognize
from ..restore.drive import restore
from ..visible.adapter import Visible
from ..rebind.run import stale


async def teach(folder, db, owner, group, builder, meters):
    class Evidence(Visible):
        def complete(self, make_result):
            data = self.owner.db

            def authorized():
                result = make_result()
                with self.owner.host._transaction():
                    self.owner._valid(self.stamp)
                    data.execute("CREATE TEMP TRIGGER approved_completion AFTER INSERT ON "
                                 "main.cell_counts BEGIN INSERT INTO terminal VALUES(1); END")
                return result
            try:
                super().complete(authorized)
            finally:
                data.execute("DROP TRIGGER IF EXISTS temp.approved_completion")


    t = clock()
    phase = meters["execution"]
    with owner.host._transaction():
        owner.db.execute("CREATE TABLE terminal(slot INTEGER PRIMARY KEY CHECK(slot=1))")
        owner.db.execute("CREATE TRIGGER lose_evidence AFTER DELETE ON cell_counts BEGIN "
                         "DELETE FROM terminal; END")
    current, kind = builder.compile(owner, group, phase)
    require(kind == "first" and group.read(owner, current, 7, phase) == 0, "cold")
    group.retire(owner, current, phase, permit_hold=True)
    with db:
        db.execute("UPDATE flow SET launch=1")

    def request(stage, n):
        if stage != "tool":
            return stage in ("serve", "observe", "begin", "item", "terminal")
        require(n == 1, "one observed operation")
        with db:
            db.execute("UPDATE flow SET asked=asked+1")
        return True

    def after(n):
        require(n == 1, "one approved operation")
        with db:
            db.execute("UPDATE flow SET execute=1, approvals=approvals+1")

    task = token_hex(32)
    episode = Evidence(owner, current, 7, 0, task, request, meters["service"])
    s = clock()
    await restore(episode, Local(folder, db, None), Counter(), after=after)
    meters["service"].update(sdk_ns=clock()-s)
    require(episode.learned and owner.meter["feedback_n"] == 1, "one lesson")
    require(recognize(folder, db), "no independent recognition")
    stale(owner, current)
    active, kind = builder.compile(owner, group, phase)
    require(kind == "changed" and active.count == 1, "updated weights")
    with owner.host._transaction():
        owner._valid(active)
        data, _ = owner._rows()
    require(data == [(7, 0)], "observed S")
    meters["feedback"].update(owner.meter)
    meters["service"].update(total_ns=clock()-t)
    return active, task, data[0][1]
