"""One admitted candidate and one possible independent demand per request."""
from collections import Counter, OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter_ns as now, process_time_ns as cpu, thread_time_ns
from types import SimpleNamespace

import numpy as np
from stream_owner import require
from ..amortize.local import Pending
from ..amortize.study import Reference
from ..clockwork.pipe import Stream
from ..clockwork.worker import Subscriber
from ..consume.learn import Reader
from ..consume.local import Key
from ..crossover.study import tasks
from ..lookup.index import Kernel


MODES = tuple("GZIRQHT")


class Arm(Subscriber):
    def __init__(self, source, batch, kind, folder, args):
        self.start_cpu = cpu()
        mode, delay, rights, enrollment = args
        require(mode in MODES and rights == dict(script=True, demand=True, preview=True)
                and all(v is True for v in rights.values()), "required scope")
        self.full = mode == "T"
        self.mode, self.delay, self.rights = ("QM" if self.full else mode), delay, rights
        self.file = Path(folder)/"scope"
        self.cache, self.tally = OrderedDict(), Counter()
        self.ticket = self.job = self.claimed = self.future = None
        self.seen = set()
        self.script = iter(tasks(batch, kind))
        self.reader = None
        if mode == "H":
            self.reader = Reader(Path(folder)/"db",
                                 SimpleNamespace(source=enrollment[0], view=enrollment[1]), "S")
        self.source, self.version = source, 0
        self.kernel = Kernel(source.n)
        self.pool = ThreadPoolExecutor(1)
        self.scratch = None
        self.epoch(1)
        require(self.scope() == "open", "no current approval")

    def retire(self):
        if self.future is not None:
            start = now()
            stamp, work, usage = self.future.result(15)
            self.future = None
            self.tally["drain_ns"] += now()-start
            if stamp:
                self.tally["vectors"] += 1
                self.tally["vector_ns"] += work
                self.tally["vector_cpu"] += usage
                self.tally["vector_late"] += int(stamp > self.due)
            else:
                self.tally["skipped"] += 1

    def preview(self, key, until, due):
        # No SDK request, value, radius, forecast history or reference label is an input.
        if self.scope() != "open" or now() >= min(due, until):
            return 0, 0, 0
        start, usage = now(), thread_time_ns()
        x = self.source.slabs[key.site, key.version]
        v = self.source.probes[key.site, key.version][key.method]
        if self.scratch is None:
            self.scratch = Kernel(self.source.n)
        out = self.scratch
        for i in range(len(v)):
            y = out.scratch if i else out.d
            np.subtract(x[i], int(v[i]), dtype=np.int16, out=y)
            np.abs(y, out=y)
            if i:
                np.add(out.d, y, out=out.d)
        # The data are already fully computed at this timestamp.
        stamp = now()
        return stamp, stamp-start, thread_time_ns()-usage

    def receive(self, args, table):
        if self.full:
            return super().receive(args, table)
        token, site, version, method, until = args
        key = Key(site, version, method)
        t = self.ticket
        require(not table and self.received is None and self.future is None and token == t.unit
                and site == t.site and version == t.version and t.observe is True
                and type(until) is int and until <= t.until and self.rights["preview"] is True,
                "hint scope")
        self.received = now()
        self.tally["tables"] += 1
        if self.received > self.due:
            return
        if self.scope() != "open" or (self.reader is not None and not self.reader.valid()):
            self.tally["refused"] += 1
            return
        self.pending = key, until
        self.future = self.pool.submit(self.preview, key, until, self.due)

    def serve(self):
        if self.future is not None and self.future.done():
            stamp, _, _ = self.future.result()
            if 0 < stamp <= self.due:
                key, until = self.pending
                self.card = key, Pending(self.scratch), until
        super().serve()
        if (self.answer is not None and self.answer[-1] == "missing" and
                self.received is not None and self.received <= self.due):
            self.answer = (*self.answer[:-1], "busy")

    def end(self):
        self.retire()
        self.pool.shutdown(wait=True)
        if self.reader is not None:
            self.reader.close()
        self.scratch = self.card = self.answer = self.job = None
        return dict(self.tally), cpu()-self.start_cpu


def listen(read, write):
    stream = Stream(read, write)
    actor = pending = source = None
    seq = trials = tables = 0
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
        (n, op, args), data = item
        require(n == seq, "ordered operations")
        seq += 1
        if op == "table":
            actor.receive(args, data)
            require(arrivals[-1] is None, "duplicate candidate")
            arrivals[-1] = actor.received
            if pending is not None:
                actor.tally["during_wait"] += 1
            if actor.claimed:
                require(actor.received > actor.due, "retrospective use")
                actor.tally["post_ack"] += 1
            continue
        require(not data and pending is None, "one active request")
        if op == "claim" and waiting:
            pending = n, args
            actor.tally["parked"] += 1
            continue
        if op == "open":
            require(source is None, "one reference set")
            size, batch, kind, folder, approved = args
            require(approved is True and kind in ("common", "separate"), "enrollment")
            stamp = now()
            source = Reference(size, 180320+batch)
            arrays = tuple(source.slabs.values())+tuple(source.probes.values())
            require(all(not a.flags.writeable for a in arrays), "read only")
            setup = now()-stamp
            result = setup
        elif op == "begin":
            require(actor is None, "previous arm active")
            arrivals = []
            actor = Arm(source, batch, kind, folder, args)
            trials += 1
            result = trials
        elif op == "arm":
            actor.retire()
            result = actor.arm(args)
            arrivals.append(None)
        elif op == "epoch":
            actor.retire()
            actor.epoch(args)
            result = True
        elif op == "claim":
            result = actor.claim(args)
        elif op == "end":
            tally, used = actor.end()
            actor = None
            tables += tally.get("tables", 0)
            result = [dict(tally, arrivals=arrivals), used]
        elif op == "close":
            require(actor is None and all(not a.flags.writeable for a in arrays), "open billing")
            result = [dict(tables=tables, trials=trials), setup, setup, cpu(), dict(stream.count)]
        else:
            raise ValueError("unexpected operation")
        stream.put([n, result])
        if op == "close":
            stream.close()
            return
