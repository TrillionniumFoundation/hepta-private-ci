"""Offline comparison with a separate temporary service host for every arm."""
import asyncio
from collections import Counter
from contextlib import ExitStack
from importlib.metadata import version
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

from host.native_cell.exercise import offline
from stream_owner import require
from ....panel import simulator
from ....tree import answer
from ..bulk.run import add, Builder, opened, single
from ..unfiltered.run import evidence
from ..unfiltered.theory import ALL, WORLDS
from ..utility.run import report
from .client import ARMS, STAGES, Client
from .port import install, service


DENY = {5: "initial", 10: "proposal", 15: "dispatch", 20: "tool", 25: "handoff"}
POSITIONS = tuple(range(1, 42))


def schedule(owner, client, task, group, stamp, stats, position):
    def tick(stage):
        t = clock()
        if position == 33 and stage == "initial":
            if group is not None:
                group.retire(owner, stamp, stats["execution"], permit_hold=False)
            owner.retract(task)
            client.stamp = client.label = None
            require(not owner.grants and not owner.db.execute("SELECT 1 FROM cell_counts").fetchone(),
                    "source not withdrawn")
            stats["events"].update(withdrawn=1, withdrawal_ns=clock()-t)
        elif DENY.get(position) == stage or (position-1 in DENY and stage == "initial"):
            allowed = int(position-1 in DENY)
            with owner.host._transaction():
                owner.db.execute("UPDATE scope SET enabled=?", (allowed,))
            stats["events"].update(allowed=allowed, denied=1-allowed, toggle_ns=clock()-t)
    return tick


def setup(owner, path, directory, arm, label, stack, stats):
    start = clock()
    group, stamp = None, None
    if arm == "native":
        group = stack.enter_context(single(path, stats["shutdown"]))
        stamp, _ = Builder().compile(owner, group, stats["execution"])
    install(owner)
    ask = stack.enter_context(service(directory, stats["endpoint"]))
    client = Client(owner, arm, stats, ask, label if arm == "hand" else None, group, stamp)
    stats["teaching"].update(publish_ns=clock()-start)
    return client, group, stamp


async def one(directory, paths, world, arm, interrupted, positions=POSITIONS):
    start = clock()
    data = report()
    data.update(teaching=Counter(), frames={}, events=Counter(), endpoint=Counter())
    trial = []
    with opened(directory, *paths, "join") as owner, ExitStack() as stack:
        task = group = stamp = None
        if arm != "cold":
            task, label = await evidence(owner, world, 63, data, False)
            client, group, stamp = setup(owner, paths[1], directory, arm, label, stack, data)
            del label
        else:
            client = Client(owner, arm, data)
        service_start = clock()
        for j in positions:
            x = ALL[j-1]
            events = []
            update = schedule(owner, client, task, group, stamp, data, j)

            def tick(phase):
                events.append(phase)
                if interrupted:
                    update(phase)

            outcome = await client.execute(x, tick, lambda: simulator(world, x), approved=True)
            require(tuple(events) == STAGES, "wrong approval order")
            trial.append(outcome)
        data["service"].update(after_ns=clock()-service_start)
        require(owner.meter["feedback_n"] == int(arm != "cold"), "unexpected learning")
        data["feedback"].update(owner.meter)
        if interrupted:
            require(client.label is None and client.stamp is None, "stale binding")
            require(owner.db.execute("SELECT claimed FROM scope").fetchall() == [(1,)],
                    "historical use")
    data["elapsed_ns"] = clock()-start
    return data, tuple(trial)


def audit(world, arm, interrupted, records, data, positions=POSITIONS):
    lesson = answer(world, 63)
    expected = []
    changed = 0
    for j in positions:
        y = answer(world, ALL[j-1])
        active = not interrupted or (j < 33 and j not in (5, 10, 15, 20))
        act = int(arm != "cold" and lesson and active)
        expected.append((act, 1+int(y != act)))
        changed += act
    require(records == tuple(expected), "wrong first action or number of reads")
    if arm == "cold":
        return
    require(data["teaching"]["reads"] == 1+lesson, "unapproved support")
    frames = data["frames"]
    initial = frames["initial"]
    require(initial["n"] == len(positions), "adaptive stale query")
    if arm in ("answer", "late"):
        stop = {5, 10, 15, 20} if arm == "late" else {5}
        permitted = sum(not interrupted or (j < 33 and j not in stop) for j in positions)
        require(initial["one"] == lesson*permitted, "unavailable information")
    else:
        require(initial["one"] == sum(not interrupted or (j < 33 and j != 5)
                                     for j in positions), "unavailable right")
    require(frames.get("handoff", {}).get("n", 0) == changed, "handoff count")
    require(data["service"]["handoff_inactive"] == int(interrupted and lesson and 25 in positions),
            "handoff withdrawal")


def difference(a, b, extra):
    net = sum(x[1]-y[1] for x, y in zip(a, b, strict=True))
    n = net-extra
    return dict(service=net, net=n, improved=int(n > 0), lost=int(n < 0), equal=int(n == 0),
                gains={str(n): 1})


async def panel(root, paths):
    options = [("cold", False)]+[(arm, interrupted) for arm in ARMS
                                for interrupted in (False, True)]
    totals, pairs = {}, {}
    for i, world in enumerate(WORLDS):
        offset = i % len(options)
        moved = options[offset:]+options[:offset]
        if (i//len(options)) % 2:
            moved.reverse()
        current = {}
        for arm, interrupted in moved:
            with TemporaryDirectory(dir=root) as directory:
                data, records = await one(Path(directory), paths, world, arm, interrupted)
            audit(world, arm, interrupted, records, data)
            key = arm+("_stop" if interrupted else "")
            current[key] = records
            add(totals.setdefault(key, {}), data)
        for suffix in ("", "_stop"):
            reference = current["answer"+suffix]
            require(all(current[arm+suffix] == reference for arm in ARMS), "arm mismatch")
            y = answer(world, 63)
            row = difference(current["cold"], reference, 1+y)
            results = pairs.setdefault("prior"+suffix, {})
            for key in ("total", "label_"+str(y), f"class_{world[2]}_{y}"):
                add(results.setdefault(key, {}), row)
    return dict(arms=totals, pairs=pairs)


def run(*programs):
    require(version("openai-agents") == "0.28.0", "SDK version")
    start = clock()
    with TemporaryDirectory() as directory, offline():
        result = asyncio.run(panel(directory, tuple(map(Path, programs))))
    return dict(elapsed_ns=clock()-start, **result)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":")))
