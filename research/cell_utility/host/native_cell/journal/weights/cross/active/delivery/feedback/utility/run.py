"""Three actual service arms after one eligible observation, with no later updates."""
import asyncio
from collections import Counter
from contextlib import closing
from importlib.metadata import version
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

from host.native_cell.exercise import offline
from stream_owner import require
from ....panel import simulator
from ..bulk.run import Builder, opened, single, add
from ..rebind.run import summary, stale
from ..reconcile.run import setup
from ..reconcile.client import disable
from .route import Route, polling
from .teach import teach
from .theory import directory, PANEL, worlds


def report():
    return dict(**summary(), approvals=Counter())


async def exercise(paths, folder, i, world, table, inputs):
    setup(folder, True)
    active, cold = folder/"run1", folder/"cold"
    active.mkdir(mode=0o700)
    cold.mkdir(mode=0o700)
    meter = {key: report() for key in ("teaching", "model", "rule", "withdraw", "fallback")}
    meter.update(pair=Counter(), verifier=Counter(), evidence=Counter())
    with (closing(sqlite3.connect(folder/"flow.db")) as db,
          opened(active, *paths, "join") as owner,
          opened(cold, *paths, "join") as local,
          single(paths[1], meter["teaching"]["shutdown"]) as worker,
          single(paths[1], meter["fallback"]["shutdown"]) as untrained,
          polling(folder, meter["verifier"]) as poll):
        stamp, task, y = await teach(folder, db, owner, worker, Builder(), meter["teaching"])
        routes = {name: Route(owner, worker, stamp, meter[name], poll) for name in ("model", "rule")}
        record = {}
        for j, x in enumerate(inputs):
            answers = {}
            for name in (("model", "rule") if (i+j) % 2 == 0 else ("rule", "model")):
                start = clock()
                route = routes[name]
                action = route.choose(x, (table, y) if name == "rule" else None)
                count = await route.serve(lambda: simulator(world, x), action, approved=True)
                meter[name]["service"].update(total_ns=clock()-start)
                answers[name] = action, count
            require(answers["rule"] == answers["model"], "same-information disagreement")
            record[x] = answers["model"]
        require(owner.meter["feedback_n"] == 1, "no later learning")

        # A proposal is pending at the moment of withdrawal.
        revoked = meter["withdraw"]
        request = Route(owner, worker, stamp, revoked, poll)
        action = request.choose(56)
        require(action == 1, "witness action")
        t = clock()
        worker.retire(owner, stamp, revoked["execution"], permit_hold=False)
        if i % 2 == 0:
            disable(db)
            owner.check(stamp)
            require(owner.compile().count == 1, "retained source")
            revoked["checks"].update(consumer=1)
        else:
            owner.retract(task)
            stale(owner, stamp)
            require(owner.compile().count == 0, "source removed")
            revoked["checks"].update(source=1)

        def forbidden():
            raise ValueError("old proposal dispatched")

        require(await request.serve(forbidden, action, approved=True) is None, "still eligible")
        require(db.execute("SELECT count(*),sum(active) FROM recognition").fetchone() == (1, 0),
                "recognition not withdrawn")
        revoked["checks"].update(revoke_ns=clock()-t)
        fallback = meter["fallback"]
        t = clock()
        prior, _ = Builder().compile(local, untrained, fallback["execution"])
        fallback["service"].update(setup_ns=clock()-t)
        require(prior.count == 0, "empty history")
        route = Route(local, untrained, prior, fallback)
        net = 0
        for x in inputs:
            start = clock()
            require(not poll(fallback["approvals"]), "old receipt should be denied")
            action = route.choose(x)
            count = await route.serve(lambda: simulator(world, x), action, approved=True)
            fallback["service"].update(total_ns=clock()-start)
            require(action == 0 and count in (1, 2), "untrained action")
            other, old = record[x]
            delta = count-old
            require(abs(delta) == int(other != action), "paired effects")
            meter["pair"].update(help=int(delta > 0), harm=int(delta < 0), tied=int(delta == 0))
            net += delta
        meter["pair"].update(worlds=1, saved=net, improved=int(net > 0),
                             worse=int(net < 0), unchanged=int(net == 0))
        meter["spread"] = {str(net): 1}
        require(not local.meter["feedback_n"] and owner.meter["feedback_n"] == 1, "no leakage")
        with closing(sqlite3.connect(folder/"meter.db")) as fees:
            n, tx, rx, duration = fees.execute(
                "SELECT count(*),sum(sent),sum(received),sum(ns) FROM cost").fetchone()
            meter["evidence"].update(n=n, sent=tx, received=rx, ns=duration)
    return meter


async def run_panel(tmp, paths):
    result = {}
    t = clock()
    table = directory()
    prep_ns = clock()-t
    for i, world in enumerate(worlds()):
        with TemporaryDirectory(dir=tmp) as sub:
            add(result, await exercise(paths, Path(sub), i, world, table, PANEL))
    return dict(totals=result, prep_ns=prep_ns)


def run(*paths):
    require(version("openai-agents") == "0.28.0", "SDK")
    binaries = tuple(Path(p).resolve(strict=True) for p in paths)
    begin = clock()
    with TemporaryDirectory() as tmp, offline():
        data = asyncio.run(run_panel(tmp, binaries))
    return dict(elapsed_ns=clock()-begin, **data)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":")))
