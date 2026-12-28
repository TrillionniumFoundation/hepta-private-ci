"""Only the reader binary is launched without site packages or access paths to the trainer."""
from contextlib import contextmanager
import os
import select
import shutil
import socket
import subprocess
import sys
from time import perf_counter_ns

import numpy as np

from ..hidden_durable import durable as d
from ..hidden_hot import study as full, wire
from ..hidden_kernel import calibrate as cal
from . import reader


class Peer(wire.Peer):
    def __init__(self, role, root, barrier=None):
        left, right = socket.socketpair()
        self.sock = left
        left.settimeout(180.)
        with right:
            fds = [right.fileno()]
            cmd = [sys.executable, "-B"]
            if role == "reader":
                cmd.append("-S")
            cmd += ["-m", "gradient_free.hidden_snapshot."+role, str(right.fileno())]
            if role == "reader":
                cmd += [str(root/"witness"), str(root/"delivery")]
            else:
                cmd.append(str(root))
            if barrier is not None:
                cmd.append(str(barrier.fileno()))
                fds.append(barrier.fileno())
            env = os.environ.copy()
            for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
                env[key] = "1"
            self.proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                         env=env, pass_fds=tuple(fds))


@contextmanager
def running(role, root, barrier=None, expected=0):
    peer = Peer(role, root, barrier)
    try:
        yield peer
    finally:
        status = peer.close()
        if status != expected and sys.exc_info()[0] is None:
            raise RuntimeError("unexpected process status", status)


def projection(geo, version, fault=0):
    return dict(full.query(geo, version), operation="materialize", fault=fault)


def checked(response, reference):
    record, raw = response
    head = full.verify(record, raw, reference)
    if raw != reference[0].astype("<f8").tobytes():
        raise ArithmeticError("different model bytes")
    return record, head


def cold(role, root, doc, expected):
    mark = perf_counter_ns()
    with running(role, root) as proc:
        result, raw = full.request(proc, doc, expected)
    result["wall_ms"] = cal.duration(mark)
    return result, raw


def start_image(root, geo, reserved):
    (root/"delivery").mkdir(mode=0o700)
    with running("publisher", root) as writer:
        full.request(writer, projection(geo, 1), "released")
    shutil.copytree(root, reserved)


def compare(root, geo, commands, references):
    records = []
    models = {name: [] for name in ("original_cold", "original_hot", "light_cold", "light_hot")}
    mark = perf_counter_ns()
    with running("publisher", root) as writer:
        warm, _ = full.request(writer, dict(full.query(geo, 1), operation="warm"), "warmed")
        writer_ms = cal.duration(mark)
        begin = perf_counter_ns()
        with running("reader", root) as fast:
            checked(full.request(fast, full.query(geo, 1), "ready"), references[0])
            preheat = cal.duration(begin)
            for j, command in enumerate(commands, 1):
                next_version = full.query(geo, j+1)
                previous = full.query(geo, j)
                submit, _ = full.request(writer, command, "published")
                full.request(fast, previous, "blocked")
                full.request(fast, next_version, "blocked")
                release, _ = full.request(writer, projection(geo, j+1), "released")
                full.request(writer, projection(geo, j+1), "unchanged")
                full.request(fast, previous, "blocked")
                actions = {
                    "original_cold": lambda: full.once(root, next_version, "ready"),
                    "original_hot": lambda: full.request(writer, next_version, "ready"),
                    "light_cold": lambda: cold("reader", root, next_version, "ready"),
                    "light_hot": lambda: full.request(fast, next_version, "ready")}
                record = dict(submit=submit, release=release)
                order = list(actions)
                for name in order[j % 4:]+order[:j % 4]:
                    record[name], head = checked(actions[name](), references[j])
                    models[name].append(head)
                records.append(record)
            (root/"coordinator").rename(root/"disconnected-coordinator")
            try:
                with full.offline(root, range(4)):
                    checked(full.request(fast, next_version, "ready"), references[-1])
                    checked(cold("reader", root, next_version, "ready"), references[-1])
            finally:
                (root/"disconnected-coordinator").rename(root/"coordinator")
    return dict(backend_warm_ms=writer_ms, reader_warm_ms=preheat, warmed_packets=warm["decoded_packets"],
                records=records, offline=True), models


def concurrency(root, geo, command, reference):
    buffers, peers = [], []
    try:
        with running("publisher", root, expected=d.EXIT) as writer:
            full.request(writer, full.query(geo, 1), "ready")
            for _ in range(2):
                left, right = socket.socketpair()
                left.settimeout(120.)
                buffers.append(left)
                with right:
                    peer = Peer("reader", root, right)
                peers.append(peer)
                wire.send(peer.sock, full.query(geo, 1))
            for socket_ in buffers:
                if wire.read(socket_, 1) != b"H":
                    raise RuntimeError("reader never entered shared lease")
            full.request(writer, dict(operation="probe"), "contended")
            wire.send(writer.sock, dict(command, fault=2))
            for signal, client in zip(buffers, peers, strict=True):
                if select.select([writer.sock], [], [], .05)[0]:
                    raise RuntimeError("writer bypassed an authorized read")
                signal.sendall(b"R")
                record, payload, _ = wire.receive(client.sock)
                checked((record, payload), reference)
            try:
                wire.receive(writer.sock)
            except EOFError:
                pass
            else:
                raise RuntimeError("interruption did not occur")
        for peer in peers:
            for n in (1, 2):
                full.request(peer, full.query(geo, n), "blocked")
    finally:
        for signal in buffers:
            signal.close()
        for peer in peers:
            peer.close()
    return dict(parallel_authorized=2, exclusive_probe_denied=True, blocked_pending=True)


def fault_checks(root, geo, command, references):
    checks = concurrency(root, geo, command, references[0])
    new = full.query(geo, 2)
    old = full.query(geo, 1)
    with running("reader", root) as query:
        with running("publisher", root) as writer:
            full.request(writer, dict(operation="recover"), "published")
            full.request(writer, command, "duplicate")
        timings = []
        for fault in (9, 10, 11, 12):
            full.request(query, old, "blocked")
            full.request(query, new, "blocked")
            mark = perf_counter_ns()
            with running("publisher", root, expected=d.EXIT) as writer:
                try:
                    writer.request(projection(geo, 2, fault))
                except EOFError:
                    pass
                else:
                    raise RuntimeError("publisher did not exit")
            timings.append(cal.duration(mark))
            full.request(query, old, "blocked")
            if fault < 12:
                full.request(query, new, "blocked")
            else:
                checked(full.request(query, new, "ready"), references[1])
        result, _ = cold("publisher", root, projection(geo, 2), "unchanged")
    return dict(checks, cut_ms=timings, repeat_ms=result["wall_ms"], final_ready=True)


def negatives(root, old_copy, geo, references):
    old = full.query(geo, 1)
    current = full.query(geo, 9)
    path = root/"delivery"/reader.NAME
    prior = (old_copy/"delivery"/reader.NAME).read_bytes()
    good = path.read_bytes()
    with running("reader", root) as peer:
        for bad in (prior, good[:-1], good[:-1]+bytes([good[-1] ^ 1])):
            path.write_bytes(bad)
            full.request(peer, old, "blocked")
            full.request(peer, current, "blocked")
        path.unlink()
        full.request(peer, current, "blocked")
        path.write_bytes(good)
        gate = root/"witness/gate.db"
        gate.rename(gate.with_suffix(".gone"))
        full.request(peer, current, "blocked")
        if gate.exists():
            raise RuntimeError("reader created a missing witness")
        gate.with_suffix(".gone").rename(gate)
        checked(full.request(peer, current, "ready"), references[-1])
        full.request(peer, dict(current, operation="submit"), "blocked")
        full.request(peer, dict(current, basis="other"), "blocked")
    with running("reader", old_copy) as fresh:
        full.request(fresh, current, "blocked")
        _, head = checked(full.request(fresh, old, "ready"), references[0])
    return dict(older_file_denied=True, malformed_denied=True, missing_denied=True,
                writer_call_denied=True, full_rollback_accepts_old=True), head
