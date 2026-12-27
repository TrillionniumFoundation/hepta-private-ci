"""Trusted test driver. The socket peer cannot choose the actor, mode or scheduling barrier."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, ExitStack
import os
import select
import socket
import subprocess
import sys
import threading
from time import monotonic_ns, perf_counter_ns as clock, sleep

from ..hidden_durable import durable as d
from ..hidden_hot import study as full, wire
from ..hidden_snapshot import harness
from ..hidden_pressure import load
from . import broker


def check(ok):
    if not ok:
        raise AssertionError("unexpected action result")


class Peer(wire.Peer):
    def __init__(self, root, actor=0, legacy=False, point="", signal=None):
        self.sock, child = socket.socketpair()
        self.sock.settimeout(120.)
        with child:
            args = [sys.executable, "-B", "-S", "-m", "gradient_free.hidden_action.broker",
                    str(child.fileno()), str(root), str(actor), "legacy" if legacy else "strict", point]
            inherit = [child.fileno()]
            if signal is not None:
                args.append(str(signal.fileno()))
                inherit.append(signal.fileno())
            self.proc = subprocess.Popen(args, pass_fds=tuple(inherit), stdin=subprocess.DEVNULL,
                                         stdout=subprocess.DEVNULL, env=os.environ.copy())


@contextmanager
def connected(root, expected=0, **kwargs):
    client = Peer(root, **kwargs)
    try:
        yield client
    finally:
        code = client.close()
        if code != expected and sys.exc_info()[0] is None:
            raise RuntimeError("broker exit", code)


def validate(response, expected):
    doc, raw, amount = response
    allowed = {"blocked": {"status"}, "queued": {"status", "ticket", "version"},
               "applied": {"status", "version"}, "recorded": {"status", "version"}}
    check(not raw and doc["status"] in expected and set(doc) == allowed[doc["status"]])
    if "ticket" in doc:
        check(len(bytes.fromhex(doc["ticket"])) == 16)
    return doc, amount


def call(client, event, status):
    return validate(client.request(event), (status,))[0]


def proposal(event, version=1, slot=0, ttl=60000):
    return dict(operation="propose", event=event, version=version, slot=slot, ttl_ms=ttl)


def prepare(client, event, **kwargs):
    queued = call(client, proposal(event, **kwargs), "queued")
    return dict(operation="perform", event=event, ticket=queued["ticket"])


def effect(root, event):
    with d.connect(root/"witness", "gate") as db:
        return db.execute("SELECT e.version,e.choice,e.decision<a.deadline "
                          "FROM effects e JOIN offers a USING(actor,event) WHERE e.actor=0 AND e.event=?",
                          (event,)).fetchone()


def deadline(root, event):
    with d.connect(root/"witness", "gate") as db:
        return db.execute("SELECT deadline FROM offers WHERE actor=0 AND event=?", (event,)).fetchone()[0]


def expire(root, event):
    when = deadline(root, event)
    sleep(max(0., (when-monotonic_ns())/1e9)+.010)
    check(monotonic_ns() >= when)


def withdraw(root, writer, geo, command, probe=None):
    broker.begin_withdrawal(root, command)
    if probe is not None:
        probe()
    full.request(writer, command, "published")
    if probe is not None:
        probe()
    full.request(writer, harness.projection(geo, command["request"]["version"]+1), "released")
    if probe is not None:
        probe()
    broker.finish_withdrawal(root, command)


@contextmanager
def paused(root, legacy=False, point="inspected"):
    endpoint, child = socket.socketpair()
    endpoint.settimeout(30.)
    with endpoint:
        with child:
            peer = Peer(root, legacy=legacy, point=point, signal=child)
        try:
            yield peer, endpoint
        finally:
            if sys.exc_info()[0] is not None:
                endpoint.close()
            code = peer.close()
            if code and sys.exc_info()[0] is None:
                raise RuntimeError("interrupted pause", code)


def waiting(pair, doc):
    peer, signal = pair
    wire.send(peer.sock, doc)
    check(wire.read(signal, 1) == b"H")


def resume(pair, expected):
    peer, signal = pair
    signal.sendall(b"R")
    return validate(wire.receive(peer.sock), (expected,))[0]


def race(root, writer, geo, command, current, expiration=False):
    # Both variants inspect before the same controlled interleaving.
    tag = "expiry" if expiration else "withdraw"
    attempts = []
    v = command["request"]["version"]
    with ExitStack() as close:
        peers = [close.enter_context(paused(root, unsafe)) for unsafe in (True, False)]
        for pair in peers:
            call(pair[0], dict(operation="ping", event="warm"), "blocked")
        for i, pair in enumerate(peers):
            ticket = prepare(current, tag+str(i), version=v, slot=i, ttl=600 if expiration else 60000)
            attempts.append(ticket)
            waiting(pair, ticket)
        probe_count = 0
        if expiration:
            expire(root, attempts[-1]["event"])
        else:
            def probe():
                nonlocal probe_count
                call(current, attempts[-1], "blocked")
                call(current, proposal("during", version=v+1), "blocked")
                probe_count += 2
            withdraw(root, writer, geo, command, probe)
        resume(peers[0], "applied")
        resume(peers[1], "blocked")
        old = effect(root, attempts[0]["event"])
        check(old[0] == v and bool(old[2]) != expiration)
        check(effect(root, attempts[1]["event"]) is None)
        call(current, attempts[1], "blocked")
        return dict(legacy_executed=True, strict_executed=False, additional_blocks=probe_count,
                    legacy_decided_before_deadline=bool(old[2]))


def reverse(root, writer, geo, command, current):
    v = command["request"]["version"]
    with paused(root, point="written") as pair:
        call(pair[0], dict(operation="ping", event="warm"), "blocked")
        work = prepare(current, "reverse", version=v, ttl=600)
        when = deadline(root, work["event"])
        waiting(pair, work)
        with ThreadPoolExecutor(max_workers=1) as pool:
            ready = threading.Event()

            def begin():
                ready.set()
                broker.begin_withdrawal(root, command)
                return monotonic_ns()

            start = monotonic_ns()
            admitted = pool.submit(begin)
            check(ready.wait(timeout=1.))
            expire(root, work["event"])
            check(not admitted.done())
            unlock = monotonic_ns()
            resume(pair, "applied")
            complete = admitted.result(timeout=10.)
        check(complete >= unlock > when)
        full.request(writer, command, "published")
        full.request(writer, harness.projection(geo, v+1), "released")
        broker.finish_withdrawal(root, command)
        check(effect(root, work["event"])[2] == 1)
        call(current, work, "recorded")
        return dict(writer_wait_ms=load.elapsed(start, complete), checked_before_deadline=True,
                    commit_after_deadline_at_least_ms=load.elapsed(when, unlock), retried_only_receipt=True)


def interrupt(root, point, doc):
    with connected(root, expected=d.EXIT, point=point) as process:
        try:
            process.request(doc)
        except EOFError:
            return
        raise RuntimeError("broker exit not observed")


def faults(root, writer, geo, command, current):
    v = command["request"]["version"]
    event = proposal("first", version=v)
    interrupt(root, "after_stage", event)
    with connected(root) as restarted:
        first = prepare(restarted, "first", version=v)
        check(first == prepare(current, "first", version=v))
    interrupt(root, "before_commit", first)
    check(effect(root, "first") is None)
    with connected(root) as restarted:
        call(restarted, first, "applied")
        call(restarted, first, "recorded")
    second = prepare(current, "second", version=v)
    interrupt(root, "after_commit", second)
    check(effect(root, "second") is not None)
    pending = prepare(current, "never", version=v)
    interrupt(root, "before_commit", pending)
    withdraw(root, writer, geo, command)
    with connected(root) as restarted:
        call(restarted, second, "recorded")
        call(restarted, first, "recorded")
        call(restarted, pending, "blocked")
        check(effect(root, "never") is None)
    with d.connect(root/"witness", "gate") as db:
        n = db.execute("SELECT count(*) FROM effects WHERE event IN ('first','second','never')").fetchone()[0]
        count = db.execute("SELECT count(*) FROM offers WHERE event='first'").fetchone()[0]
        check(n == 2 and count == 1)
    return dict(process_exits=4, recovered_offers=count, effects=n, stale_retry_blocked=True,
                prior_receipt_visible=True)


def contention(root, current, version):
    with ExitStack() as close:
        peers = [close.enter_context(connected(root)) for _ in range(4)]
        for peer in peers:
            call(peer, dict(operation="ping", event="warm"), "blocked")
        shared = prepare(current, "unique", version=version)
        pool = close.enter_context(ThreadPoolExecutor(max_workers=len(peers)))
        gate = threading.Barrier(len(peers), timeout=10.)

        def run(peer):
            gate.wait()
            return validate(peer.request(shared), ("applied", "recorded"))[0]["status"]

        results = list(pool.map(run, peers))
        check(results.count("applied") == 1 and effect(root, "unique")[0] == version)
    return dict(applied=results.count("applied"), recorded=results.count("recorded"))


def negatives(root, current, version):
    bound = prepare(current, "bound", version=version)
    bad = dict(bound, ticket=("1" if bound["ticket"][0] != "1" else "2")+bound["ticket"][1:])
    for other in (bad, dict(bound, actor=0), dict(bound, event="different"),
                  proposal("bound", version=version, slot=1), proposal("bound", version=version, ttl=12)):
        call(current, other, "blocked")
    with connected(root, actor=1) as wrong:
        call(wrong, bound, "blocked")
        call(wrong, proposal("other", version=version), "blocked")
    with d.connect(root/"witness", "gate") as db, d.transaction(db):
        state = d.admin(db)
        before = state["delivery"]["hash"]
        state["delivery"]["hash"] = "x"*64
        d.put(db, state)
    call(current, bound, "blocked")
    with d.connect(root/"witness", "gate") as db, d.transaction(db):
        state = d.admin(db)
        state["delivery"]["hash"] = before
        d.put(db, state)
        db.execute("UPDATE runtime SET generation=generation+1")
    call(current, bound, "blocked")
    check(effect(root, "bound") is None)
    call(current, prepare(current, "new", version=version), "applied")
    return dict(wrong_actor_blocked=True, binding_blocked=True, clock_change_blocked=True,
                snapshot_change_blocked=True, new_generation_works=True)


def controls(root, geo, commands):
    with harness.running("publisher", root) as writer, connected(root) as current:
        full.request(writer, dict(full.query(geo, 1), operation="warm"), "warmed")
        expiry = race(root, writer, geo, commands[0], current, True)
        stale = race(root, writer, geo, commands[0], current)
        inverse = reverse(root, writer, geo, commands[1], current)
        repair = faults(root, writer, geo, commands[2], current)
        competing = contention(root, current, 4)
        mismatch = negatives(root, current, 4)
    return dict(expiry=expiry, stale=stale, inverse=inverse, repair=repair,
                concurrent=competing, mismatch=mismatch)
