"""Decisions have access only to the eligible model or the independently derived rule."""
from contextlib import contextmanager
import os
import subprocess
import sys
from time import perf_counter_ns as clock

from stream_owner import require
from .......execute import search
from ..rebind.port import receive
from .theory import first


@contextmanager
def polling(folder, cost):
    t = clock()
    p = subprocess.Popen([sys.executable, "-B", "-m", __package__+".status", folder],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                         env={"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                              "TMPDIR": os.fspath(folder), "OPENAI_AGENTS_DISABLE_TRACING": "1"})
    try:
        ready = receive(p)
        require(ready == b"ready\n", "no local verifier")
        cost.update(starts=1, received=len(ready), start_ns=clock()-t)

        def poll(meter):
            begin = clock()
            p.stdin.write(b"V\n")
            p.stdin.flush()
            line = receive(p)
            require(line in (b"Y\n", b"N\n"), "missing status")
            meter.update(queries=1, received=len(line), sent=2, check_ns=clock()-begin,
                         denied=int(line == b"N\n"))
            return line == b"Y\n"
        yield poll
    finally:
        t = clock()
        p.stdin.close()
        code = p.wait(timeout=20)
        p.stdout.close()
        require(code == 0, "verifier failure")
        cost.update(close_ns=clock()-t)


class Route:
    def __init__(self, owner, group, snapshot, stats, poll=None):
        self.owner, self.group, self.stamp = owner, group, snapshot
        self.stats, self.poll = stats, poll

    def usable(self):
        if self.poll is not None and not self.poll(self.stats["approvals"]):
            return False
        self.owner.check(self.stamp)
        return True

    def choose(self, x, rule=None):
        require(self.usable(), "not eligible")
        start = clock()
        if rule is None:
            worker, = self.group.jobs
            value = worker.read(self.stamp.bundle, x, self.stats["execution"][worker.mode])
            action = int(value >= 0)
        else:
            table, observed = rule
            action = first(table, x, observed)
        self.stats["service"].update(model_ns=clock()-start)
        require(self.usable(), "expired decision")
        return action

    async def serve(self, make_market, action, *, approved=False):
        require(approved is True and action in (0, 1), "service permission")
        if not self.usable():
            self.stats["checks"].update(withheld=1)
            return None
        market = make_market()
        options = ("D", "S") if action else ("S", "D")
        route = self

        class Guard:
            def probe(self, name):
                require(route.usable(), "lost permission")
                return market.probe(name)

        start = clock()
        result = await search(Guard(), options, record=None, approved=True)
        self.stats["service"].update(sdk_ns=clock()-start)
        require(result in ("Y", "EY") and market.actual == list(options[:len(result)]),
                "wrong actual reads")
        self.stats["service"].update(reads=len(result), tasks=1, errors=len(result)-1)
        return len(result)
