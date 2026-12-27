"""Two independent local children. The schedule service never receives the future demand."""
from contextlib import contextmanager
import json
from subprocess import PIPE, Popen
import sys
from time import perf_counter_ns as now, process_time_ns as cpu, sleep

from prefix import encoded
from stream_owner import require
from .archive import load
from .model import begin, elapsed
from .public import prepare, classify, answer


class Clock:
    def __init__(self, root):
        self.data, self.counts = load(root, testing=True)
        self.pending = None
        self.metadata = [(s, len(rows), None) for s, rows in self.data.items()]

    def send(self, cmd):
        if cmd[0] == "inventory":
            require(self.pending is None, "clock still armed")
            return [(s, len(rows), self.counts[s]) for s, rows in self.data.items()]
        if cmd[0] == "next":
            require(self.pending is None, "prior key active")
            _, stage, index = cmd
            key, prefix, self.pending = self.data[stage][index]
            return [key, prefix]
        require(cmd[0] == "start" and self.pending is not None, "no armed clock")
        _, due = cmd
        while (wait := due-now()) > 0:
            sleep(wait/1e9)
        y, self.pending = self.pending, None
        return [now(), y]

    def done(self):
        return self.pending is None


class Desk:
    def __init__(self, root):
        self.service, self.raw = prepare(root)
        self.metadata = []
        self.slot = None

    def send(self, cmd):
        action = cmd[0]
        if action == "direct":
            require(self.slot is None and cmd[3] is True and cmd[4] is True, "unapproved direct or audit")
            self.slot, self.key = cmd[1], tuple(cmd[2])
            self.started = False
            self.prepared = self.served = None
            self.ready = 0
            self.direct = self.service.search_direct_flight(*self.key)
            return [*classify(self.direct), len(self.direct)]
        require(self.slot is not None and cmd[1] == self.slot, "unbound slot")
        if action == "prepare":
            require(cmd[2] is True and self.prepared is None and not self.started, "early grant")
            self.prepared = self.service.search_onestop_flight(*self.key)
            self.ready = now()
            return None
        if action == "take":
            require(cmd[2] is True and not self.started, "no normal grant")
            self.started = True
            used = cmd[3] is True and self.prepared is not None
            self.served = self.prepared if used else self.service.search_onestop_flight(*self.key)
            return [used, len(self.served), now()]
        require(action == "end", "unknown operation")
        # Drop application state before replying. The approved audit has its own timed phase.
        direct, served, prepared, key = self.direct, self.served, self.prepared, self.key
        self.direct = self.served = self.prepared = self.slot = self.key = None
        close = now()
        start = begin()
        require([v.model_dump() for v in direct] == answer(self.raw, key, connect=False), "direct mismatch")
        if prepared is not None or served is not None:
            want = answer(self.raw, key, connect=True)
            for rows in (prepared, served):
                if rows is not None:
                    got = [[leg.model_dump() for leg in route] for route in rows]
                    require(got == want, "connection mismatch")
        return [self.ready, close, *elapsed(start)]

    def done(self):
        return self.slot is None


def child(which, root):
    from ..trial import offline
    with offline():
        start = begin()
        handler = (Clock if which == "clock" else Desk)(root)

        def reply(msg):
            sys.stdout.buffer.write(encoded(msg)+b"\n")
            sys.stdout.buffer.flush()

        reply([handler.metadata, elapsed(start)])
        for raw in sys.stdin.buffer:
            cmd = json.loads(raw)
            if cmd[0] == "meter":
                reply(cpu())
            elif cmd[0] == "stop":
                require(handler.done(), "abandoned request")
                reply(cpu())
                return
            else:
                result = handler.send(cmd)
                if result is not None:
                    reply(result)
        raise ValueError("unexpected closure")


class Port:
    def __init__(self, worker):
        self.worker, self.tx, self.rx = worker, 0, 0

    def put(self, *cmd):
        data = encoded(cmd)+b"\n"
        self.tx += self.worker.stdin.write(data)
        self.worker.stdin.flush()

    def get(self):
        data = self.worker.stdout.readline()
        require(bool(data), "child stopped")
        self.rx += len(data)
        return json.loads(data)

    def call(self, *cmd):
        self.put(*cmd)
        return self.get()


@contextmanager
def open_child(which, root, record):
    require(which in ("clock", "desk"), "unknown role")
    start = begin()
    # The isolated SDK may live in a self-cleaning wheel overlay.
    code = (f"import sys;sys.path[:]={sys.path!r};"
            f"from {__package__}.worker import child; child({which!r},{str(root)!r})")
    with Popen([sys.executable, "-IB", "-c", code], stdin=PIPE, stdout=PIPE, stderr=PIPE) as worker:
        try:
            stream = Port(worker)
            metadata, costs = stream.get()
            record[which+"_ready"] = [*elapsed(start), *costs]
            yield stream, metadata
            start = begin()
            total = stream.call("stop")
            worker.stdin.close()
            require(worker.wait(timeout=15) == 0, "local worker exit")
            record[which+"_stop"] = elapsed(start)
            record[which+"_total"] = [total, stream.tx, stream.rx]
        except BaseException:
            if worker.poll() is None:
                worker.kill()
            raise
