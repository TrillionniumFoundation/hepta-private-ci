"""Compare cold launches from identical stopped synthetic states."""
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from ...durable import Refused, open_db
from ...replay import steps
from ..combine.recover import double
from ..replay import toy
from ..delta.replay import final
from ..host import storage
from ..sole import authority, recover
from .start import Channel, CASES

ERRORS = {
    "version": ("reader", "UPDATE meta SET version='legacy'"),
    "missing": ("host", "DELETE FROM last"),
    "behind": ("host", "UPDATE last SET i=i-1"),
    "ahead": ("host", "UPDATE last SET i=i+2"),
    "reader": ("reader", "UPDATE latest SET seq=seq+1"),
    "unexpected_receipt": ("sender", "INSERT INTO accepted SELECT max(seq)+1,x'57',x'4B' FROM accepted"),
    "lost_ack": ("sender", "DELETE FROM accepted WHERE seq=(SELECT max(seq) FROM accepted)"),
    "checkpoint": ("sender", "UPDATE checkpoint SET trial=trial-1"),
    "gap": ("sender", "DELETE FROM intents WHERE i=(SELECT min(i) FROM intents)"),
}


def duplicate(source, folder):
    return copytree(source, Path(folder)/"clone")


def db(root, side):
    return storage.host_db(root) if side == "host" else open_db(root, side)


def inventory(root):
    state = []
    for side in ("host", "sender", "reader"):
        conn = db(root, side)
        try:
            state.append(tuple(conn.iterdump()))
        finally:
            conn.close()
    return state


def altered(source, case, name, side, sql):
    with TemporaryDirectory(prefix="startup-inconsistent-") as folder:
        root = duplicate(source, folder)
        conn = db(root, side)
        with conn:
            conn.execute(sql)
        conn.close()
        before = inventory(root)
        try:
            channel = Channel(root, case)
        except Refused:
            if name == "stop":
                for endpoint, table in (("sender", "checkpoint"), ("reader", "latest"), ("host", "last"),
                                        ("sender", "intents"), ("sender", "accepted")):
                    conn = db(root, endpoint)
                    assert conn.execute("SELECT disabled FROM meta").fetchone() == (1,)
                    assert conn.execute("SELECT count(*) FROM "+table).fetchone() == (0,)
                    conn.close()
            else:
                assert inventory(root) == before
            return True
        channel.close()
        raise AssertionError("inconsistent state reached readiness")


def inconsistent(cases=CASES, checks=ERRORS):
    with TemporaryDirectory(prefix="startup-stopped-") as root:
        authority.initialize(root, "sole")
        channel = authority.Channel(root, "sole")
        for i, op in enumerate(steps(toy()), 1):
            if op == b"F":
                break
            assert channel.step(i, op)
        channel.close()
        rows = {}
        for case in cases:
            refused = {k: altered(root, case, k, side, sql) for k, (side, sql) in checks.items()}
            stopped = {k: altered(root, case, "stop", k, "UPDATE meta SET disabled=1")
                       for k in ("host", "sender", "reader")}
            rows[case] = dict(refused=refused, stopped=stopped)
        return rows


def replay_cut(root, case, index, tail, fault):
    with TemporaryDirectory(prefix="startup-copy-") as folder:
        copy = duplicate(root, folder)
        tick = perf_counter_ns()
        channel = Channel(copy, case)
        assert channel.prefix == recover.PREFIX[fault]
        blocked = False
        if channel.pending:
            try:
                channel.step(index+1, b"B")
            except Refused:
                blocked = True
            assert blocked
        answer = channel.step(index)
        if fault == "before_admission":
            assert answer == b""
            answer = channel.step(index, tail[0])
        elapsed = perf_counter_ns()-tick
        assert answer
        sent, returned, low_sent, low_returned, cached = channel.detail
        notes = dict(channel.stats, elapsed_ns=elapsed, blocked=blocked, host_wire=sent+returned,
                     child_wire=low_sent+low_returned, duplicate=cached)
        replies = [answer]
        for j, op in enumerate(tail[1:], index+1):
            replies.append(channel.step(j, op))
        channel.close()
        return notes, (replies, final(copy, "delta")[0])


def fault_cases(fault, cases, reference):
    dual = fault in ("first_ack", "second_staged")
    operations = list(steps(double() if dual else toy()))
    with TemporaryDirectory(prefix="startup-fault-") as root:
        authority.initialize(root, "sole")
        channel = authority.Channel(root, "sole", fault)
        prefix = []
        for index, op in enumerate(operations, 1):
            answer = channel.step(index, op)
            if answer is None:
                break
            prefix.append(answer)
        assert channel.failed
        channel.close()
        snapshots = {}
        first = None
        for case in cases:
            result, (replies, state) = replay_cut(root, case, index, operations[index-1:], fault)
            assert (prefix+replies, state) == reference
            key = tuple(result[k] for k in ("blocked", "host_wire", "child_wire", "duplicate"))
            if first is None:
                first = key
            assert first == key
            snapshots[case] = result
        return snapshots


def synthetic():
    references = {dual: recover.cut("sole", "none", dual)[1] for dual in (False, True)}
    cuts = {}
    for idx, fault in enumerate(recover.FAULTS):
        start = idx % len(CASES)
        dual = fault in ("first_ack", "second_staged")
        cuts[fault] = fault_cases(fault, CASES[start:]+CASES[:start], references[dual])
    return dict(cuts=cuts, invalid=inconsistent())
