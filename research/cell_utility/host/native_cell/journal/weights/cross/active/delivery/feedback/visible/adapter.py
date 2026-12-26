"""Local host callbacks for one approved, sequential, two-option simulation."""
from host import LEARN
from host.native_cell.utility.replay import enroll
from stream_owner import opaque, require
from ...model import forward
from ..policy import TEST


class Visible:
    def __init__(self, owner, stamp, slot, first, task, request, meter):
        self.owner, self.stamp = owner, stamp
        self.task, self.key = task, opaque(task)
        self.slot, self.first = slot, first
        self.request, self.meter = request, meter
        self.grant = self.observer = self.pending = None
        self.open = self.served = self.learned = self.begun = self.closed = False
        self.reserved = self.observation_requested = False
        self.attempts = self.index = 0
        require(type(slot) is int and slot in TEST and type(first) is int
                and first == int(forward(stamp.bundle.weights, slot) >= 0), "model action")

    def stop_observing(self):
        if self.observer is not None:
            self.observer.abort()
            self.observer = None

    def stop(self):
        self.stop_observing()
        self.open = False
        self.pending = None

    def current(self):
        if self.closed or not self.open:
            return False
        try:
            self.owner.check(self.stamp)
        except (PermissionError, ValueError):
            self.stop()
            self.meter.update(invalidated=1)
            return False
        return True

    def permitted(self, stage, count=1):
        if not self.current():
            return False
        allowed = self.request(stage, count)
        return self.current() and allowed is True

    def reserve(self):
        require(not self.begun and not self.closed, "single service")
        self.begun = self.open = True
        with self.owner.host._transaction():
            require(not self.owner.db.execute("SELECT 1 FROM claim WHERE task=?",
                                              (self.key,)).fetchone(), "reserved")
            self.owner._valid(self.stamp)
            self.owner.db.execute("INSERT INTO claim VALUES(?,0)", (self.key,))
        self.reserved = True
        if not self.permitted("serve"):
            self.stop()
        return self.open

    def begin(self, agent):
        require(not self.served and self.open and self.reserved and not self.observation_requested,
                "new observation")
        self.observation_requested = True
        if not self.permitted("observe"):
            return
        host = self.owner
        self.grant = src, lease, approval = enroll(host, LEARN)
        with host.host._transaction():
            host._valid(self.stamp)
            host._authorize(self.grant, LEARN)
            host.db.execute("INSERT INTO entry VALUES(?,?,?,?,?,?,?)",
                            (self.key, opaque(lease), opaque(approval), self.slot,
                             self.first, "service", host.purpose))
        host.grants[self.key] = self.grant
        if not self.permitted("begin"):
            return
        self.observer = host.start(src, self.task, 0, agent, learn=lease, approval=approval)
        self.observer.begin(accepted=True)

    def schedule(self, number):
        require(self.observation_requested and self.pending is None and not self.served
                and number == self.attempts+1
                and number in (1, 2), "sequential schedule")
        if not self.permitted("tool", number):
            self.stop()
            return False
        self.pending = number
        return True

    def invoke(self, number, perform):
        if not self.current():
            return None
        require(number in (1, 2) and self.pending == number and not self.served, "no approved dispatch")
        self.pending = None
        self.attempts += 1
        self.meter.update(actual=1)
        return perform()

    def item(self, make_event):
        if self.observer is None:
            return
        self.index += 1
        if not self.permitted("item", self.index):
            self.stop_observing()
            return

        def getter():
            self.meter.update(items=1)
            return make_event()
        self.observer.push(getter, accepted=True)

    def complete(self, make_result):
        require(not self.served and self.pending is None and self.attempts in (1, 2), "result")
        self.served = True
        self.meter.update(served=1)
        if self.observer is None or not self.permitted("terminal"):
            self.stop_observing()
            return

        def getter():
            self.meter.update(terminals=1)
            return make_result()
        require(self.observer.finish(getter, accepted=True, success=True) == "learned",
                "SDK terminal")
        self.learned = True
        self.meter.update(learned=1)

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.stop()
        if not self.reserved:
            return
        host = self.owner
        if not self.learned and self.grant is not None:
            host.host.revoke(self.grant[1])
            host.grants.pop(self.key, None)
            host.pin = None
        with host.host._transaction():
            if self.served:
                require(host.db.execute("UPDATE claim SET done=1 WHERE task=? AND done=0",
                                        (self.key,)).rowcount == 1, "one completion")
            if self.learned:
                host._valid()
                data, _ = host._rows()
                require(data[-1] == (self.slot, self.first ^ (self.attempts-1)),
                        "terminal alignment")
            else:
                require(host.db.execute("SELECT 1 FROM entry WHERE task=?", (self.key,)).fetchone()
                        is None, "denied observation")
