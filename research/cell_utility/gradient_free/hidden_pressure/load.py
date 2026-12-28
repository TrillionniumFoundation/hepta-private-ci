"""Matched repeated reads, finite mixed traffic and observations at the publication gaps."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, ExitStack, nullcontext
from dataclasses import dataclass
import math
import os
import socket
import statistics
import subprocess
import sys
import threading
from time import perf_counter_ns as clock

from ..hidden_hot import study as full, wire
from ..hidden_snapshot import harness
from . import guard

CLIENTS = 4


def elapsed(start, end=None):
    return ((clock() if end is None else end)-start)/1e6


def summarize(seq):
    items = sorted(seq)
    return dict(n=len(items), median=statistics.median(items), p95=items[math.ceil(.95*len(items))-1],
                p99=items[math.ceil(.99*len(items))-1], maximum=max(items), total=sum(items))


class Client(wire.Peer):
    def __init__(self, root, bounded, barrier=None, shrink=False):
        self.sock, child = socket.socketpair()
        self.sock.settimeout(120.)
        with child:
            if shrink:
                child.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 1024)
            self.capacity = child.getsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF)
            module = "hidden_pressure.bounded" if bounded else "hidden_snapshot.reader"
            command = [sys.executable, "-B", "-S", "-m", "gradient_free."+module,
                       str(child.fileno()), str(root/"witness"), str(root/"delivery")]
            inherit = [child.fileno()]
            if barrier is not None:
                command.append(str(barrier.fileno()))
                inherit.append(barrier.fileno())
            self.proc = subprocess.Popen(command, pass_fds=tuple(inherit),
                                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                         env=os.environ.copy())


@contextmanager
def client(root, bounded, **kwargs):
    peer = Client(root, bounded, **kwargs)
    try:
        yield peer
    finally:
        code = peer.close()
        if code and sys.exc_info()[0] is None:
            raise RuntimeError("reader failed", code)


@dataclass(frozen=True)
class Call:
    index: int
    start: int
    end: int
    ready: bool
    amount: int

    def latency(self):
        return elapsed(self.start, self.end)


def checked(meta, raw, doc, reference, expected=None):
    status = meta["status"]
    if expected is not None and status != expected:
        raise ArithmeticError("unauthorized result or unexpected denial")
    if status == "blocked" and not raw:
        return False
    if (status != "ready" or meta["version"] != doc["version"] or meta["digest"] != reference[1].hex()
            or raw != reference[0].astype("<f8").tobytes()):
        raise ArithmeticError("wrong payload")
    return True


def read(peer, index, doc, ref, expected):
    start = clock()
    meta, raw, amount = peer.request(doc)
    end = clock()
    return Call(index, start, end, checked(meta, raw, doc, ref, expected), amount)


def burst(pool, peers, doc, ref, count, expected):
    gate = threading.Barrier(len(peers)+1, timeout=60.)

    def sample(i, peer):
        gate.wait()
        return [read(peer, i, doc, ref, expected) for _ in range(count)]

    pending = [pool.submit(sample, i, peer) for i, peer in enumerate(peers)]
    gate.wait()
    return pending


def collect(pending):
    return [row for job in pending for row in job.result(timeout=120.)]


def both(peers, geo, v, refs, published):
    started = clock()
    calls = []
    for i, peer in enumerate(peers):
        calls.append(read(peer, i, full.query(geo, v), refs[v-1], "blocked"))
        calls.append(read(peer, i, full.query(geo, v+1), refs[v], "ready" if published else "blocked"))
    return calls, elapsed(started)


def fence(root, cmd, bounded):
    return guard.queued(root/"witness", cmd) if bounded else nullcontext()


def describe(calls):
    return dict(n=len(calls), complete=sum(q.ready for q in calls), refused=sum(not q.ready for q in calls),
                bytes=sum(q.amount for q in calls), latency_ms=summarize(q.latency() for q in calls),
                per_endpoint_max_ms=sorted(max(q.latency() for q in calls if q.index == i)
                                           for i in range(CLIENTS)))


def measure(root, geo, refs, commands, bounded):
    stable, busy, tests, intervals, records = [], [], [], [], []
    with ExitStack() as close:
        start = clock()
        writer = close.enter_context(harness.running("publisher", root))
        full.request(writer, dict(full.query(geo, 1), operation="warm"), "warmed")
        writer_ms = elapsed(start)
        start = clock()
        peers = [close.enter_context(client(root, bounded)) for _ in range(CLIENTS)]
        for i, peer in enumerate(peers):
            read(peer, i, full.query(geo, 1), refs[0], "ready")
        readers_ms = elapsed(start)
        pool = close.enter_context(ThreadPoolExecutor(max_workers=CLIENTS))
        for j, command in enumerate(commands, 1):
            doc = full.query(geo, j)
            active = collect(burst(pool, peers, doc, refs[j-1], 16, "ready"))
            stable.extend(active)
            intervals.append(elapsed(min(q.start for q in active), max(q.end for q in active)))
            pending = burst(pool, peers, doc, refs[j-1], 64, None)
            start = clock()
            with fence(root, command, bounded):
                admitted = clock()
                submit, _ = full.request(writer, command, "published")
                done = clock()
                ongoing = collect(pending)
                busy.extend(ongoing)
                # Quiesce each connection before the explicit gap probes.
                drained = clock()
                before, gap_ms = both(peers, geo, j, refs, False)
                tests.extend(before)
                publish, _ = full.request(writer, harness.projection(geo, j+1), "released")
                public = clock()
                if bounded:
                    guard.finish(root, command)
            released = clock()
            after, post_ms = both(peers, geo, j, refs, True)
            tests.extend(after)
            first_deny = min(q.end for q in ongoing+before if not q.ready)
            first_ready = min(q.end for q in after if q.ready)
            late_starts = sum(q.ready and q.start >= done for q in ongoing)
            if late_starts:
                raise ArithmeticError("post-commit stale request")
            records.append(dict(total_ms=elapsed(start, released), fence_ms=elapsed(start, admitted),
                                submit_ms=submit["wall_ms"], release_ms=publish["wall_ms"],
                                release_check_ms=elapsed(public, released),
                                drain_ms=elapsed(done, drained), gap_probes_ms=gap_ms, post_probes_ms=post_ms,
                                active_writer_ms=elapsed(start, admitted)+submit["wall_ms"]
                                +publish["wall_ms"]+elapsed(public, released),
                                concurrent_success=sum(q.ready for q in ongoing),
                                complete_after_submit=sum(q.ready and q.end >= done for q in ongoing),
                                started_after_submit=sum(q.start >= done for q in ongoing),
                                stale_starts=late_starts, first_denial_offset_ms=elapsed(start, first_deny),
                                observed_gap_ms=elapsed(first_deny, first_ready),
                                first_current_ms=elapsed(start, first_ready)))
    report = dict(writer_warm_ms=writer_ms, four_readers_warm_ms=readers_ms, stable=describe(stable),
                  concurrent=describe(busy), probes=describe(tests), stable_active_ms=sum(intervals),
                  stable_requests_per_second=len(stable)*1000/sum(intervals), records=records)
    report["measures_ms"] = {key: summarize(record[key] for record in records)
                             for key in ("total_ms", "active_writer_ms", "observed_gap_ms", "first_current_ms")}
    return report
