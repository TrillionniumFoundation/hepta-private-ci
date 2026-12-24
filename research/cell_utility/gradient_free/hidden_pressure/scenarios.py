"""Finite admission probes, delayed clients and recovery with a detached trusted writer."""
from array import array
from concurrent.futures import wait, ThreadPoolExecutor
from contextlib import ExitStack
import fcntl
import json
import select
import shutil
import socket
import subprocess
import sys
from termios import FIONREAD
from time import perf_counter_ns as clock

from ..hidden_durable import durable as d
from ..hidden_hot import study as full, wire
from ..hidden_snapshot import harness
from . import guard, load


def require(value):
    if not value:
        raise RuntimeError("unexpected recovery or transport state")


def complete(root, writer, geo, command, bounded):
    version = command["request"]["version"]+1
    full.request(writer, harness.projection(geo, version), "released")
    if bounded:
        guard.finish(root, command)


def barge(root, writer, geo, command, refs, bounded):
    version = command["request"]["version"]
    doc = full.query(geo, version)
    with ExitStack() as close:
        signal, child = socket.socketpair()
        signal.settimeout(120.)
        close.enter_context(signal)
        with child:
            held = close.enter_context(load.client(root, bounded, barrier=child))
        peers = [close.enter_context(load.client(root, bounded)) for _ in range(3)]
        for i, peer in enumerate(peers):
            load.read(peer, i, doc, refs[version-1], "ready")
        pool = close.enter_context(ThreadPoolExecutor(max_workers=3))
        wire.send(held.sock, doc)
        require(wire.read(signal, 1) == b"H")
        full.request(writer, dict(operation="probe"), "contended")
        mark = clock()
        with load.fence(root, command, bounded):
            wire.send(writer.sock, command)
            require(not select.select([writer.sock], [], [], .05)[0])
            jobs = load.burst(pool, peers, doc, refs[version-1], 8, None)
            wait(jobs, timeout=.5)
            released = clock()
            signal.sendall(b"R")
            record, raw, _ = wire.receive(held.sock)
            load.checked(record, raw, doc, refs[version-1], "ready")
            meta, body, _ = wire.receive(writer.sock)
            require(not body and meta["status"] == "published")
            done = clock()
            probes = load.collect(jobs)
            complete(root, writer, geo, command, bounded)
        elapsed = load.elapsed(mark)
        for i, peer in enumerate(peers):
            load.read(peer, i, doc, refs[version-1], "blocked")
            load.read(peer, i, full.query(geo, version+1), refs[version], "ready")
    before = [p for p in probes if p.end <= released]
    if bounded:
        require(not any(p.ready for p in probes))
    return dict(held_ready=True, held_ms=load.elapsed(mark, released), writer_done_ms=load.elapsed(mark, done),
                post_release_submit_ms=load.elapsed(released, done), end_to_end_ms=elapsed,
                completed_before_release=len(before), granted_before_release=sum(p.ready for p in before),
                granted_total=sum(p.ready for p in probes), blocked_total=sum(not p.ready for p in probes),
                attempted=len(probes))


def queued_bytes(peer):
    count = array("i", [0])
    fcntl.ioctl(peer.sock.fileno(), FIONREAD, count, True)
    return int(count[0])


def queued(root, writer, geo, command, refs, bounded):
    v = command["request"]["version"]
    doc = full.query(geo, v)
    with load.client(root, bounded) as peer:
        start = clock()
        wire.send(peer.sock, doc)
        require(select.select([peer.sock], [], [], 30.)[0])
        # Observe the queue length only. Do not copy any frame data until after publication.
        observed = queued_bytes(peer)
        require(observed > len(refs[v-1][0].tobytes()))
        sent = clock()
        with load.fence(root, command, bounded):
            full.request(writer, command, "published")
            complete(root, writer, geo, command, bounded)
        live = clock()
        meta, body, incoming = wire.receive(peer.sock)
        received = clock()
        require(incoming == observed)
        load.checked(meta, body, doc, refs[v-1], "ready")
        load.read(peer, 0, doc, refs[v-1], "blocked")
        load.read(peer, 0, full.query(geo, v+1), refs[v], "ready")
        return dict(frame_bytes=incoming, buffer_bytes=peer.capacity, queued_before_submission=True,
                    first_request_to_read_ms=load.elapsed(start, received),
                    unread_at_least_ms=load.elapsed(sent, live), received_after_publication=True,
                    after_publication_ms=load.elapsed(live, received), retry_old_blocked=True)


def parse_partial(raw, doc, reference):
    n, m = wire.HEADER.unpack_from(raw)
    prefix = n+wire.HEADER.size
    require(prefix <= len(raw) < prefix+m)
    meta = json.loads(raw[wire.HEADER.size:prefix])
    expected = reference[0].astype("<f8").tobytes()
    require(meta["status"] == "ready" and meta["version"] == doc["version"]
            and meta["digest"] == reference[1].hex() and m == len(expected))
    blocked = b'{"status":"blocked"}'
    extra = wire.HEADER.pack(len(blocked), 0)+blocked
    trailing = len(extra) if raw.endswith(extra) else 0
    fragment = raw[prefix:len(raw)-trailing]
    require(0 < len(fragment) < m and fragment == expected[:len(fragment)])
    return dict(declared_model_bytes=m, received_model_bytes=len(fragment),
                missing_model_bytes=m-len(fragment), received_total_bytes=len(raw),
                trailing_control_bytes=trailing, complete_frames=0)


def stalled(root, writer, geo, command, refs, bounded):
    version = command["request"]["version"]
    doc = full.query(geo, version)
    with load.client(root, bounded, shrink=True) as peer:
        # Do not consume any bytes, even the header, while the new model is being committed.
        wire.send(peer.sock, doc)
        peer.sock.shutdown(socket.SHUT_WR)
        require(select.select([peer.sock], [], [], 30.)[0])
        waiting = queued_bytes(peer)
        state, _, _ = writer.request(dict(operation="probe"))
        start = clock()
        with load.fence(root, command, bounded):
            full.request(writer, command, "published")
            submitted = clock()
            complete(root, writer, geo, command, bounded)
        live = clock()
        raw = bytearray()
        while True:
            part = peer.sock.recv(65536)
            if not part:
                break
            raw.extend(part)
        done = clock()
        record = parse_partial(bytes(raw), doc, refs[version-1])
        require(not bounded or not record["trailing_control_bytes"])
        record.update(buffer_bytes=peer.capacity, queued_at_start=waiting,
                      shared_lock_observed=state["status"] == "contended",
                      submit_ms=load.elapsed(start, submitted), release_ms=load.elapsed(submitted, live),
                      eof_ms=load.elapsed(start, done), total_to_live_ms=load.elapsed(start, live))
    with load.client(root, bounded) as fresh:
        load.read(fresh, 0, doc, refs[version-1], "blocked")
        load.read(fresh, 0, full.query(geo, version+1), refs[version], "ready")
    return dict(record, reconnected=True)


def controlled(root, geo, commands, refs, bounded):
    with harness.running("publisher", root) as writer:
        full.request(writer, dict(full.query(geo, 1), operation="warm"), "warmed")
        return dict(barge=barge(root, writer, geo, commands[0], refs, bounded),
                    queue=queued(root, writer, geo, commands[1], refs, bounded),
                    stall=stalled(root, writer, geo, commands[2], refs, bounded))


def cut(root, geo, command, point):
    folder = root/"witness"
    if point == 0:
        args = [sys.executable, "-B", "-S", "-m", "gradient_free.hidden_pressure.guard", str(folder)]
        run = subprocess.run(args, input=d.canonical(command).encode(), stdout=subprocess.PIPE, timeout=90.)
        require(run.returncode == d.EXIT and not run.stdout)
        return
    with guard.queued(folder, command), harness.running("publisher", root, expected=d.EXIT) as writer:
        if point == 2:
            doc = dict(command, fault=2)
        else:
            full.request(writer, command, "published")
            doc = harness.projection(geo, 2, point)
        try:
            writer.request(doc)
        except EOFError:
            pass
        else:
            raise RuntimeError("interruption failed")


def recover(root, geo, command, references, point):
    folder = root/"witness"
    cut(root, geo, command, point)
    require(not guard.idle(folder))
    wrong = dict(command, request=dict(command["request"], ordinal=command["request"]["ordinal"]+1))
    with load.client(root, True) as guard_peer, load.client(root, False) as unchecked:
        for n in (1, 2):
            load.read(guard_peer, 0, full.query(geo, n), references[n-1], "blocked")
        # A bypass control shows what the old local witness alone would authorize.
        exposed = [n for n in (1, 2) if load.read(unchecked, 0, full.query(geo, n), references[n-1], None).ready]
        try:
            with guard.queued(folder, wrong, resume=True):
                raise RuntimeError("mismatched resume")
        except PermissionError:
            pass
        require(not guard.idle(folder))
        start = clock()
        with guard.queued(folder, command, resume=True), harness.running("publisher", root) as writer:
            full.request(writer, dict(operation="recover"), "published" if point == 2 else "idle")
            full.request(writer, command, "published" if point == 0 else "duplicate")
            full.request(writer, command, "duplicate")
            full.request(writer, harness.projection(geo, 2), "unchanged" if point == 12 else "released")
            load.read(guard_peer, 0, full.query(geo, 2), references[1], "blocked")
            guard.finish(root, command)
            live = clock()
        require(guard.idle(folder))
        load.read(guard_peer, 0, full.query(geo, 1), references[0], "blocked")
        load.read(guard_peer, 0, full.query(geo, 2), references[1], "ready")
        with d.connect(folder, "gate") as conn:
            receipts = conn.execute("SELECT count(*) FROM receipt").fetchone()[0]
            require(receipts == 1 and d.admin(conn)["version"] == 2)
        return dict(point=point, reader_both_blocked=True, bypass_versions=exposed, wrong_retry_rejected=True,
                    verified_repair_ms=load.elapsed(start, live), verified_once=True, receipts=receipts)


def failures(initial, geo, command, references):
    result = []
    for point in (0, 2, 12):
        root = initial.parent/("case-"+str(point))
        shutil.copytree(initial, root)
        result.append(recover(root, geo, command, references, point))
    return result
