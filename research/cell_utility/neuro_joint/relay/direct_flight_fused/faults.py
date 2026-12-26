"""Exhaust every clean prefix and check real stream interruptions."""
from contextlib import contextmanager
import socket

from ..direct_flight.simulator import check
from ..direct_flight_rank.rank import packet
from ..direct_flight_delta.codec import ACK
from .channel import Ledger, Combined, terminal


def prefixes(n=576):
    root, peer = Ledger(True, n), Ledger(False, n)
    result = dict(prefixes=0, pending_up=0, pending_down=0, both=0)

    def inspect():
        u, d = root.applied, peer.applied
        check(d <= u <= d+1 and peer.confirmed == d, "trusted causality")
        for sender, receiver in ((root, peer), (peer, root)):
            check(0 <= sender.confirmed <= receiver.applied <= sender.proposed <= n
                  and sender.pending <= 1, "prefix")
        result["prefixes"] += 1
        result["pending_up"] += peer.pending
        result["pending_down"] += root.pending
        result["both"] += root.pending and peer.pending

    inspect()
    for seq in range(1, n+1):
        for action in (peer.propose, root.accept, root.propose, peer.accept):
            action(seq)
            inspect()
            check(root.confirmed == max(0, root.applied-1), "downstream delay")
    check(root.pending == 1 and not peer.pending, "before final receipt")
    inspect()  # terminal sent but not yet received
    root.finish(terminal(n))
    inspect()
    check(not root.pending, "terminal confirmed")
    return result


@contextmanager
def pair(n=2):
    a, b = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
    with a, b:
        yield Combined(a, 0, 1, {}, "rank", n), Combined(b, 1, 0, {}, "rank", n)


def rejected(fn):
    try:
        fn()
    except (ValueError, OSError, EOFError):
        return
    raise AssertionError("unexpected success")


def finish_round(root, peer, seq):
    peer.offer(seq, 1)
    check(root.accept(seq, None) == 1, "upload")
    root.offer(seq, 2)
    check(peer.accept(seq, 1) == 3, "installed")


def faults():
    results = {}

    def log(name, a, b):
        results[name] = [a.path.summary(), b.path.summary()]

    with pair() as (a, b):
        b.offer(1, 1)
        a.accept(1, None)
        a.stream.close()
        rejected(lambda: b.accept(1, 1))
        check(b.path.pending and b.path.confirmed == 0, "missing answer")
        log("no_reply", a, b)
    with pair() as (a, b):
        finish_round(a, b, 1)
        b.stream.close()
        rejected(lambda: a.accept(2, None))
        check(a.path.pending and not a.path.confirmed, "lost next upload")
        log("lost_next", a, b)
    for name, payload in (("repeated", packet(1, 2)), ("future", packet(3, 2)),
                          ("truncated", packet(2, 2)[:-1])):
        with pair() as (a, b):
            finish_round(a, b, 1)
            b.stream.sendall(payload)
            b.stream.shutdown(socket.SHUT_WR)
            rejected(lambda: a.accept(2, None))
            check(a.path.applied == 1 and a.path.pending and a.path.stopped, "abandoned upload")
            log(name, a, b)
    for name, payload in (("missing_terminal", b""), ("short_terminal", terminal(2)[:1]),
                          ("wrong_terminal", terminal(1)), ("data_as_terminal", packet(2, 2)),
                          ("close_as_terminal", b"FS02")):
        with pair() as (a, b):
            finish_round(a, b, 1)
            finish_round(a, b, 2)
            b.stream.sendall(payload)
            b.stream.shutdown(socket.SHUT_WR)
            rejected(a.finish)
            check(a.path.confirmed == 1 and a.path.pending and a.path.stopped, "abandoned terminal")
            log(name, a, b)
    with pair() as (a, b):
        finish_round(a, b, 1)
        b.offer(2, 3)
        a.accept(2, None)
        a.stream.sendall(packet(1, 2))
        rejected(lambda: b.accept(2, 1))
        check(b.path.pending == 1 and b.path.applied == 1, "duplicate reply")
        log("duplicate_reply", a, b)
    with pair() as (a, b):
        finish_round(a, b, 1)
        finish_round(a, b, 2)
        b.finish()
        a.finish()
        check(not a.path.pending and not b.path.pending, "both confirmed")
        log("complete", a, b)
        rejected(a.finish)
        rejected(b.finish)
    return results
