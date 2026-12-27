"""Early claims are parked. Reading frames never advances the authorized synthetic clock."""
from collections import Counter
import os
from pathlib import Path
import subprocess
import sys
from threading import Lock
from time import perf_counter_ns as now

from stream_owner import require
from ..clockwork.bridge import Child, reaped
from ..clockwork.pipe import Stream
from ..clockwork.worker import Subscriber


def listen(read, write):
    stream = Stream(read, write)
    actor = pending = None
    next_seq = 0
    arrivals = []
    stream.put(["online"])
    while True:
        waiting = actor and actor.ticket and actor.job is None
        item = stream.get(actor.due if waiting else None)
        if item is None:
            actor.serve()
            if pending:
                n, claim = pending
                pending = None
                stream.put([n, actor.claim(claim)])
            continue
        (seq, op, args), table = item
        require(seq == next_seq, "message order")
        next_seq += 1
        if op == "table":
            actor.receive(args, table)
            require(arrivals[-1] is None, "one table per task")
            arrivals[-1] = actor.received
            if pending is not None:
                actor.tally["during_wait"] += 1
            if actor.claimed:
                require(actor.received > actor.due, "retrospective use")
                actor.tally["post_ack"] += 1
            continue
        require(not table and pending is None, "concurrent control")
        if op == "claim" and waiting:
            pending = seq, args
            actor.tally["parked"] += 1
            continue
        if op == "open":
            require(actor is None, "one start")
            actor = Subscriber(args)
            result = [actor.source_time, actor.init_time]
        elif op == "arm":
            result = actor.arm(args)
            arrivals.append(None)
        elif op == "epoch":
            actor.epoch(args)
            result = True
        elif op == "claim":
            result = actor.claim(args)
        elif op == "close":
            result = actor.close()+[dict(stream.count)]
            # Full batch of independent arrival stamps. Never used by the forecaster.
            result[0]["arrivals"] = arrivals
        else:
            raise ValueError("unexpected operation")
        stream.put([seq, result])
        if op == "close":
            stream.close()
            return


class Consumer(Child):
    def __init__(self, folder, n, batch, kind, mode, delay, owner=None):
        self.meter, self.writer, self.reader = Counter(), Lock(), Lock()
        self.folder, self.seq = Path(folder), 0
        self.set_scope("open")
        rights = dict(script=True, demand=True, all=mode == "U", preview=mode[0] in "HQ")
        enrollment = [owner.source, owner.view] if mode[0] == "H" else []
        root = Path(__file__).resolve().parents[3]
        code = (f"import sys;sys.path.insert(0,{str(root)!r});"
                "from host.stream30.pickup.pipe import listen;"
                "listen(int(sys.argv[1]), int(sys.argv[2]))")
        self.cpu_before = reaped()
        phase = now()
        r1, w1 = os.pipe()
        r2, w2 = os.pipe()
        try:
            self.proc = subprocess.Popen([sys.executable, "-IB", "-c", code, str(r1), str(w2)],
                                         pass_fds=(r1, w2), stdin=subprocess.DEVNULL,
                                         stdout=subprocess.DEVNULL)
        except BaseException:
            os.close(r2)
            os.close(w1)
            raise
        finally:
            os.close(r1)
            os.close(w2)
        self.io = Stream(r2, w1)
        try:
            require(self.io.get() == (["online"], b""), "startup")
            self.meter["launch"] = now()-phase
            self.call("open", [n, batch, kind, mode, delay, rights, str(folder), enrollment])
        except BaseException:
            self.stop()
            raise

    def send(self, op, args, table):
        with self.writer:
            seq = self.seq
            self.seq += 1
            self.io.put([seq, op, args], table)
            return seq

    def call(self, op, args=None, table=b""):
        start = now()
        try:
            if op == "table":
                self.send(op, args, table)
                return None
            # A parked request must not hold the writer lock needed for the table.
            with self.reader:
                n = self.send(op, args, table)
                (seq, value), payload = self.io.get()
                require(n == seq and not payload, "wrong receipt")
                return value
        finally:
            self.meter[op] += now()-start
