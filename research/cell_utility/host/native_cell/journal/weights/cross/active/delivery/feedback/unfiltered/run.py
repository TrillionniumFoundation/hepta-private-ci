"""Each path executes its own approved SDK service. Only one optional label is learned."""
import asyncio
from collections import Counter
from importlib.metadata import version
from itertools import permutations
import json
from pathlib import Path
from secrets import token_hex
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

from host.native_cell.exercise import offline
from stream_owner import require
from ....panel import simulator
from ..bulk.run import add, Builder, opened, single
from ..rebind.run import stale
from ..utility.run import report
from ..utility.route import Route
from .gate import disable, install, Local, polling
from .theory import ALL, EXAMPLE, PANEL, WORLDS, choose, order, rule, votes

ARMS = ("cold", "spontaneous", "prior")


async def evidence(owner, world, z, stats, spontaneous):
    start = clock()
    task = token_hex(32)
    role = "service" if spontaneous else "lesson"
    before = owner.compile() if spontaneous else None
    market = simulator(world, z)
    t = clock()
    reads, label = await owner.execute(role, z, 0, task, market, approved=True,
                                       observe=True, snapshot=before)
    require(reads == 1+label == len(market.actual), "one approved outcome")
    stats["teaching"].update(n=1, reads=reads, sdk_ns=clock()-t, targets=int(spontaneous),
                              total_ns=clock()-start)
    if spontaneous:
        stale(owner, before)
        stats["service"].update(tasks=1, reads=reads, errors=reads-1)
    return task, label


async def execute_inputs(owner, local, paid, world, public, label, stats):
    things = {}
    asked = []
    start = clock()
    for x, query, count in public:
        if query:
            asked.append(x)
            action = paid.choose(x)
            route = paid
            require(action == rule(count, label), "different from exact rule")
        else:
            require(count == 30, "nontrivial branch")
            action, route = 0, local
        reads = await route.serve(lambda: simulator(world, x), action, approved=True)
        require(reads in (1, 2), "confirmed service")
        stats["service"].update(initial=int(query), covered_reads=reads if query else 0)
        things[x] = reads
    stats["service"].update(after_ns=clock()-start)
    return things, asked


async def withdraw(owner, group, stamp, poll, mode, task, public, asked, stats):
    t = clock()
    shadow = report()
    route = Route(owner, group, stamp, shadow, poll)
    pending = route.choose(asked[0]) if asked else None
    group.retire(owner, stamp, shadow["execution"], permit_hold=False)
    if mode == "consumer":
        disable(owner)
        owner.check(stamp)
    else:
        owner.retract(task)
        stale(owner, stamp)

    def forbidden():
        raise ValueError("old action attempted")

    if pending is not None:
        require(await route.serve(forbidden, pending, approved=True) is None, "stale proposal")
    repeated = []
    for x, query, _ in public:
        if query:
            repeated.append(x)
            require(not poll(stats["review"]), "unavailable source reused")
    require(asked == repeated, "query schedule changed")
    require(owner.db.execute("SELECT granted FROM use_scope").fetchone() == (1,),
            "historical approval")
    stats["withdrawal"] = shadow
    stats["checks"].update({mode: 1, "elapsed_ns": clock()-t})


async def trial(directory, paths, name, world, instruction, mode, *, inputs=ALL):
    now = clock()
    z, public = instruction
    data = report()
    data.update(teaching=Counter(), review=Counter(), verifier=Counter())
    with opened(directory, *paths, "join") as owner:
        local = Local(owner, None, None, data)
        if name == "cold":
            done, asked = await execute_inputs(owner, local, None, world, public, None, data)
            require(not asked and not owner.meter["feedback_n"], "cold policy")
        else:
            spontaneous = name == "spontaneous"
            task, label = await evidence(owner, world, z, data, spontaneous)
            t = clock()
            with single(paths[1], data["shutdown"]) as group:
                stamp, _ = Builder().compile(owner, group, data["execution"])
                install(owner, stamp)
                with polling(directory, data["verifier"]) as poll:
                    paid = Route(owner, group, stamp, data, poll)
                    data["teaching"].update(publish_ns=clock()-t)
                    done, asked = await execute_inputs(owner, local, paid, world, public,
                                                       label, data)
                    if spontaneous:
                        done[EXAMPLE] = data["teaching"]["reads"]
                    data["service"].update(pre_withdrawal_ns=clock()-now)
                    require(owner.meter["feedback_n"] == 1, "no later observation")
                    data["feedback"].update(owner.meter)
                    await withdraw(owner, group, stamp, poll, mode, task, public, asked, data)
    data["elapsed_ns"] = clock()-now
    return data, tuple(done[x] for x in inputs)


def plans():
    z = choose()
    arms = {"cold": (None, tuple((x, False, 30) for x in ALL))}
    for name, query, tasks in (("spontaneous", EXAMPLE, PANEL), ("prior", z, ALL)):
        ask = set(order(query, tasks))
        arms[name] = query, tuple((x, x in ask, votes(query, x)) for x in tasks)
    return arms


def compare(a, b):
    diff = tuple(x-y for x, y in zip(a, b, strict=True))
    d = sum(diff)
    return dict(help=diff.count(1), harm=diff.count(-1), ties=diff.count(0),
                improved=int(d > 0), worse=int(d < 0), same=int(d == 0),
                saved=d, gains={str(d): 1})


async def panel(root, paths):
    t = clock()
    strategy = plans()
    prep = clock()-t
    totals, pairs, strata = {}, {}, {}
    rotations = tuple(permutations(ARMS))
    for i, world in enumerate(WORLDS):
        mode = "consumer" if (i+i//6) % 2 == 0 else "source"
        reads = {}
        for name in rotations[(i+i//6) % 6]:
            with TemporaryDirectory(dir=root) as directory:
                data, reads[name] = await trial(Path(directory), paths, name, world,
                                                strategy[name], mode)
                add(totals.setdefault(name, {}), data)
        first = "S" if reads["cold"][0] == 1 else "D"
        part = strata.setdefault(first, {})
        for name in ARMS:
            add(part.setdefault(name, {}), dict(worlds=1, first=reads[name][0],
                                                 rest=sum(reads[name][1:]), all=sum(reads[name])))
        for a, b in (("cold", "spontaneous"), ("cold", "prior"), ("spontaneous", "prior")):
            add(pairs.setdefault(a+"_minus_"+b, {}), compare(reads[a], reads[b]))
    return dict(selected=strategy["prior"][0], prep_ns=prep, arms=totals, pairs=pairs, strata=strata)


def run(*programs):
    require(version("openai-agents") == "0.28.0", "SDK")
    paths = tuple(map(Path, programs))
    start = clock()
    with TemporaryDirectory() as root, offline():
        result = asyncio.run(panel(root, paths))
    return dict(elapsed_ns=clock()-start, **result)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":")))
