"""Matched origins, before E only. Each arm interrupts and recovers its own active copy."""
from contextlib import closing
import os
from pathlib import Path
from shutil import copytree
from time import perf_counter_ns as now
from unittest.mock import patch

from ...durable import Refused, open_db
from ...replay import steps
from ..deadline.custody import owner, CTX
from ..deadline.timed import Attempt
from ..delta import transport
from ..host import storage
from ..sole import authority
from ..startup import workers
from .confirm import Grant

LIMIT = 15_000_000_000
CASE = "once_parallel"
SIDES = ("host", "sender", "reader")
TABLES = (("meta", "last"), ("meta", "intents", "accepted", "checkpoint"), ("meta", "latest", "consumed"))


def toy(parallel):
    batch = ((1, 1), (1, 3), (4, 5), (13, 6)) if parallel else ((1, 1),)
    return (((batch,),)*8,)


def snapshot_locked(root):
    out = []
    for side, tables in zip(SIDES, TABLES, strict=True):
        with closing(storage.host_db(root) if side == "host" else open_db(root, side)) as db:
            out.append(tuple(db.execute("SELECT * FROM "+name+" ORDER BY rowid").fetchall()
                             for name in tables))
    return tuple(out)


def audit(root):
    with owner(root):
        data = snapshot_locked(root)
        encoded, stats = transport.canonical(root, "delta")
        return data, encoded, stats


def origin(root, trial, index, destination):
    with owner(root):
        with closing(storage.host_db(root)) as db:
            scope, = db.execute("SELECT scope FROM meta").fetchone()
            assert db.execute("SELECT i FROM last").fetchone() == (index-1,)
        before, stats = transport.canonical(root, "delta")
        grant = Grant(True, scope, index, b"E", authority.HOST_VERSION, authority.NEW)
        return dict(root=copytree(root, destination), grant=grant, trial=trial, initial=stats["events"],
                    window=len(before[-1][0]) > 14)


def launch(root):
    app = Attempt(root, CASE, budget=LIMIT)
    assert app.open
    return app


def points(tasks, base, cuts):
    tick = now()
    root = Path(base)/"source"
    root.mkdir()
    with owner(root):
        authority.initialize(root, "sole")
    app = launch(root)
    trial, prepared = 0, []
    try:
        for index, op in enumerate(steps(tasks), 1):
            target = False
            if op == b"E":
                trial += 1
                target = trial in cuts
            if target:
                app.close()
                point = origin(root, trial, index, Path(base)/str(trial))
                app = launch(root)
            result = app.step(index, op, LIMIT)
            assert result
            if target:
                assert result == b"K"
                app.close()
                ledger, encoded, stats = audit(root)
                assert point["window"] == (stats["events"] > point["initial"])
                point.update(final=ledger, reference=encoded, events=stats["events"])
                prepared.append(point)
                app = launch(root)
    finally:
        app.close()
    _, encoded, stats = audit(root)
    assert encoded[3] and len(prepared) == len(cuts)
    return prepared, dict(events=stats["events"], windows=stats["delivered"], wrong=stats["live_wrong"],
                          commands=index, trials=trial, elapsed_ns=now()-tick)


class Lost:
    def __init__(self, pipe, cut, marker):
        self.pipe, self.cut, self.marker = pipe, cut, marker

    def send_bytes(self, data):
        # The first and only new user command in this particular launch is E.
        if ((self.cut == "consumed" and data == b"NK")
                or (self.cut == "done" and data[:1] == b"Y")
                or (self.cut == "admitted" and data[-1:] == b"E")):
            self.marker.value = 1
            os._exit(92 if self.cut == "consumed" else 93)
        self.pipe.send_bytes(data)

    def close(self):
        self.pipe.close()


class Interrupted:
    def __init__(self, role, cut, marker):
        self.__name__, self.cut, self.marker = role, cut, marker

    def __call__(self, *args):
        values = list(args)
        position = dict(consumed=2, done=3, admitted=4)[self.cut]
        values[position] = Lost(values[position], self.cut, self.marker)
        getattr(workers, self.__name__)(*values)


def crash(root, grant, phase):
    role = "reader" if phase == "consumed" else "host"
    marker = CTX.RawValue("i", 0)
    with patch.object(workers, role, Interrupted(role, phase, marker)):
        app = launch(root)
    try:
        assert app.channel.admitted == app.channel.endpoint.known == grant.index-1
        tick = now()
        try:
            app.step(grant.index, grant.command, LIMIT)
        except Refused:
            assert marker.value and app.channel.failed
            app.expired("peer_exit", tick, LIMIT)
        else:
            raise AssertionError("required interruption was not observed")
    finally:
        app.close()
    assert not app.group.alive() and marker.value
