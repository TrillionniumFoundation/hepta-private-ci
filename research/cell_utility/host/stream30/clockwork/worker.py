"""Independent consumer, one fixed synthetic service script and one active job per process."""
from collections import OrderedDict, Counter
from pathlib import Path
from types import SimpleNamespace
from time import perf_counter_ns as now, process_time_ns as cpu, sleep

import numpy as np

from stream_owner import require
from ..amortize.study import Reference
from ..consume.learn import Reader
from ..consume.local import Approval, Key
from ..crossover.study import tasks
from ..lookup.index import DIM, Kernel, reduce
from .pipe import Stream


class Subscriber:
    def __init__(self, args):
        start = now()
        n, b, kind, mode, delay, rights, folder, enrollment = args
        require(rights.get("script") is True and rights.get("demand") is True, "job not authorized")
        require(mode in ("G", "L", "U", "HM", "HE", "QM", "QE") and
                (mode != "U" or rights.get("all") is True), "mode")
        self.mode, self.delay, self.rights = mode, delay, rights
        self.file = Path(folder)/"scope"
        self.cache, self.tally = OrderedDict(), Counter()
        self.ticket = self.job = self.claimed = None
        self.seen = set()
        self.script = iter(tasks(b, kind))
        self.reader = None
        if mode[0] == "H":
            who = SimpleNamespace(source=enrollment[0], view=enrollment[1])
            self.reader = Reader(Path(folder)/"db", who, "S")
        mark = now()
        self.source = Reference(n, 180320+b)
        self.kernel = Kernel(n)
        self.source_time = now()-mark
        self.version = 0
        self.epoch(1)
        self.init_time = now()-start

    def scope(self):
        return self.file.read_text("ascii")

    def epoch(self, v):
        require(v == self.version+1 and v in (1, 2) and
                (self.ticket is None or self.claimed), "version")
        self.version = v
        self.ticket = self.job = self.claimed = None
        self.cache.clear()
        if self.mode == "U":
            require(self.scope() == "open", "directory not approved")
            for site in range(6):
                for i in range(6):
                    key = Key(site, v, i)
                    self.cache[key] = self.query(key, None, "warm")

    def query(self, key, radius, label):
        start = now()
        x = self.source.slabs[key.site, key.version]
        target = self.source.probes[key.site, key.version][key.method]
        out = self.kernel.compute(x, target, radius)
        self.tally[label] += 1
        self.tally[label+"_ns"] += now()-start
        return out

    def arm(self, fields):
        t = Approval(**fields)
        require((self.ticket is None or self.claimed) and t.unit not in self.seen and
                t.service is True and t.version == self.version and
                self.scope() != "off", "not admitted")
        self.ticket, self.claimed = t, False
        self.seen.add(t.unit)
        self.job = self.card = None
        self.received = None
        start = now()
        self.due = start+self.delay*1000000
        require(self.due < t.until, "expired")
        return [start, self.due]

    def receive(self, args, table):
        token, site, version, method, valid_until = args
        t = self.ticket
        require(self.received is None and t is not None and token == t.unit and
                site == t.site and version == t.version and t.observe is True and
                type(valid_until) is int and valid_until <= t.until and
                self.rights["preview"] is True and self.mode[0] in "HQ", "unexpected table")
        key = Key(site, version, method)
        values = np.frombuffer(table, dtype="<u4")
        require(len(values) == 255*DIM+1 and values[-1] == self.source.n and
                bool((values[1:] >= values[:-1]).all()), "incomplete cumulative table")
        self.received = now()
        if self.received <= self.due:
            self.card = key, values, valid_until
        self.tally["tables"] += 1

    def serve(self):
        # The physical timer has fired. No access to a claim (or to the hidden method) above.
        wake = now()
        require(wake >= self.due and self.job is None, "not due")
        t = self.ticket
        row = next(self.script)
        key = row.key
        require(key.site == t.site and key.version == t.version, "request schedule")
        self.job = row
        scope = self.scope()
        if scope == "off" or now() >= t.until:
            self.answer = self.card = None
            self.tally["denied"] += 1
            return
        radius = reduce(key, key.version, row.points)
        used = "missing"
        if key in self.cache:
            self.cache.move_to_end(key)
            value = int(self.cache[key].data[radius])
            used = "cached"
        elif self.mode == "L":
            index = self.query(key, None, "lazy")
            if len(self.cache) == 6:
                self.cache.popitem(last=False)
            self.cache[key] = index
            value = int(index.data[radius])
            used = "built"
        else:
            if self.card is not None:
                if self.card[0] != key:
                    used = "wrong"
                elif (scope != "open" or (self.reader is not None and not self.reader.valid())
                      or now() >= self.card[2]):
                    used = "invalid"
                else:
                    used = "taken"
            value = (int(self.card[1][radius]) if used == "taken"
                     else self.query(key, radius, "direct"))
        ready = now()
        self.answer = value, wake, ready, used
        self.card = None
        self.tally["served"] += 1

    def claim(self, args):
        t = self.ticket
        if (self.job is None or self.answer is None or self.scope() == "off" or now() >= t.until or
                len(args) != 5 or type(args[1]) is not int or type(args[3]) is not int or
                type(args[2]) is not dict or type(args[4]) is not list or
                not all(type(v) is int for v in list(args[2].values())+args[4]) or
                args != [t.unit, self.job.context, vars(self.job.key), self.job.key.version,
                         self.job.points]):
            self.tally["declined"] += 1
            return None
        value, wake, ready, kind = self.answer
        if kind == "missing" and self.received is not None and self.received > self.due:
            kind = "late"
        if self.claimed:
            self.tally["repeat"] += 1
        else:
            self.tally["claimed"] += 1
            self.claimed = True
        return [value, self.due, wake, ready, self.received, kind, now()]

    def close(self):
        if self.reader is not None:
            self.reader.close()
        return [dict(self.tally), self.source_time, self.init_time, cpu()]


def listen(read, write):
    channel = Stream(read, write)
    actor = None
    next_seq = 0
    channel.put(["online"])
    while True:
        waiting = actor and actor.ticket and actor.job is None
        item = channel.get(actor.due if waiting else None)
        if item is None:
            actor.serve()
            continue
        (seq, op, args), table = item
        require(seq == next_seq, "message order")
        next_seq += 1
        if op == "table":
            actor.receive(args, table)
            continue
        if waiting:
            # Even an early SDK claim does not advance the independently scheduled query.
            while now() < actor.due:
                sleep(max(0, (actor.due-now())/1e9))
            actor.serve()
        require(not table, "unexpected payload")
        if op == "open":
            require(actor is None, "open once")
            actor = Subscriber(args)
            result = [actor.source_time, actor.init_time]
        elif op == "arm":
            result = actor.arm(args)
        elif op == "epoch":
            actor.epoch(args)
            result = True
        elif op == "claim":
            result = actor.claim(args)
        elif op == "close":
            result = actor.close()+[dict(channel.count)]
        else:
            raise ValueError("operation")
        channel.put([seq, result])
        if op == "close":
            channel.close()
            break
