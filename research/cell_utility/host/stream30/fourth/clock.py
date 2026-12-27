"""Independent replay clock. Publish overlap diagnostics only after completed service."""
from contextlib import contextmanager
from pathlib import Path
import sys
from subprocess import Popen, PIPE
from time import process_time_ns as cpu
import json

from prefix import encoded
from stream_owner import require
from ..trial import offline
from ..connection.public import answer, schedule
from ..connection.model import begin, elapsed, allow
from ..connection.worker import Clock, Port
from .archive import scoped, jobs, POOLS
from .model import fit, ALL


def summarize(root, rows):
    """Post-service feature reconstruction and same-rule replay. No SDK predictions as labels."""
    phase = begin()
    db = schedule(root)
    facts = {}
    for stage, data in rows.items():
        collection = []
        for task, key, prefix, y in data:
            direct = answer(db, key, connect=False)
            x = (min(2, len(direct)),
                 int(any(d["available_seats"].get("economy", 0) > 0 for d in direct)), *prefix)
            collection.append((task, key, x, y))
        facts[stage] = collection
    seen = {r for s, recs in facts.items() if s[0] != "F" for r in recs}
    report = {}
    for pool in POOLS:
        models, record, _, support = fit(root, pool, allow())
        for stage, group, delay in jobs():
            if group != pool or delay != 2:
                continue
            ctr = dict(n=0, earlier=0, exact=0, absent_group=0, events=0, different=0,
                       subgroup=[[0, 0], [0, 0]])
            all_rows = {a: [0]*4 for a in ALL}
            unique_rows = {a: [0]*4 for a in ALL}
            for row in facts[stage]:
                task, key, x, y = row
                old = stage.startswith("F") and row in seen
                empty = int(x[0] == 0)
                ctr["n"] += 1
                ctr["earlier"] += int(old)
                ctr["exact"] += int(x in support)
                ctr["absent_group"] += int(record["calibration"][empty][1] == 0)
                ctr["events"] += int(y)
                ctr["different"] += int(y and not old)
                ctr["subgroup"][empty][0] += int(y)
                ctr["subgroup"][empty][1] += 1
                for a in ALL:
                    p = models[a].choose(x, record["selected"].get(a))
                    for report_for in ([all_rows] if old else [all_rows, unique_rows]):
                        slot = report_for[a]
                        slot[0] += int(p)
                        slot[1] += int(p and y)
                        slot[2] += int(p and not empty)
                        slot[3] += int(not p and empty)
            report[stage+"_"+pool] = dict(summary=ctr, counts=all_rows, filtered=unique_rows)
    return report, elapsed(phase)


class Replay(Clock):
    def __init__(self, root):
        self.root = root
        self.groups, self.counts, self.public_hash = scoped(Path(root), "FCGO", test=True)
        self.data = {stage: [row[1:] for row in series] for stage, series in self.groups.items()}
        self.metadata = [(s, len(items), None) for s, items in self.data.items()]
        self.pending = None
        self.closed = False

    def send(self, cmd):
        require(not self.closed, "scope closed")
        if cmd[0] == "audit":
            require(self.done(), "no pending task")
            self.closed = True
            return [self.public_hash, *summarize(self.root, self.groups)]
        return super().send(cmd)


def child(root):
    def write(value):
        sys.stdout.buffer.write(encoded(value)+b"\n")
        sys.stdout.buffer.flush()
    with offline():
        start = begin()
        gate = Replay(root)
        write([gate.metadata, elapsed(start)])
        for raw in sys.stdin.buffer:
            cmd = json.loads(raw)
            if cmd[0] == "stop":
                require(gate.closed and gate.done(), "incomplete")
                write(cpu())
                return
            write(cpu() if cmd[0] == "meter" else gate.send(cmd))
        raise ValueError("premature closure")


@contextmanager
def start_clock(root, phases):
    begin_at = begin()
    code = (f"import sys;sys.path[:]={sys.path!r};"
            f"from {__package__}.clock import child; child({str(root)!r})")
    with Popen([sys.executable, "-IB", "-c", code], stdin=PIPE, stdout=PIPE, stderr=PIPE) as worker:
        try:
            stream = Port(worker)
            metadata, setup = stream.get()
            phases["clock_ready"] = [*elapsed(begin_at), *setup]
            yield stream, metadata
            t = begin()
            total = stream.call("stop")
            worker.stdin.close()
            require(worker.wait(timeout=15) == 0, "clock exit")
            phases["clock_stop"] = elapsed(t)
            phases["clock_total"] = [total, stream.tx, stream.rx]
        except BaseException:
            if worker.poll() is None:
                worker.kill()
            raise
