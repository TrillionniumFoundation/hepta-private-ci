"""One optional paid lesson per live epoch. Unobserved service outcomes are for scoring only."""
import asyncio
from collections import Counter
from contextlib import nullcontext
from importlib.metadata import version
import json
from pathlib import Path
from secrets import token_hex
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

from host.native_cell.exercise import offline
from stream_owner import require
from ....panel import simulator
from ....tree import answer
from ..bulk.run import add, opened, single
from ..policy import TEST, WORLDS, restrict
from ..rebind.run import stale, summary
from .planner import primary


ARMS = ("natural", "fixed", "option", "hand")


def publish(owner, group, data):
    start = clock()
    snap = owner.compile()
    data["checks"].update(compile_ns=clock()-start, publications=1)
    if group:
        group.bind(owner, snap, data["execution"], "install")
    return snap


def approved(owner, snap):
    with owner.host._transaction():
        owner._valid(snap)
        events, _ = owner._rows()
        require(len(events) == snap.count == len(owner.grants), "support mismatch")
    return events


def select(plan, arm, i, rows):
    state, paid = plan.start, 0
    for x, y in rows:
        state = restrict(state, x, y)
        paid += int(x not in TEST)
    require(paid <= 1, "spent twice")
    return plan.select(arm, i, state, paid)


def direct(rows, x):
    active = [h for h in WORLDS if all(answer(h, z) == y for z, y in rows)]
    require(bool(active), "empty support")
    return int(2*sum(answer(h, x) for h in active) > len(active))


def choose(owner, group, snap, x, data):
    if group is not None:
        return group.read(owner, snap, x, data["execution"])
    rows = approved(owner, snap)
    act = direct(rows, x)
    owner.check(snap)
    return act


def retire(owner, group, snap, data, keep=True):
    if group is not None:
        group.retire(owner, snap, data["execution"], permit_hold=keep)


def reset(owner, snap, sources, tasks, data):
    t = clock()
    for task in sources:
        owner.retract(task)
    require(not owner.grants and not owner.db.execute("SELECT 1 FROM entry").fetchone()
            and not owner.db.execute("SELECT 1 FROM cell_counts").fetchone(), "old lesson remains")
    stale(owner, snap)
    require(owner.db.execute("SELECT count(*),sum(done) FROM claim").fetchone() == (tasks, tasks),
            "completed claims changed")
    data["checks"].update(revoked=len(sources), reset_ns=clock()-t, stale=1, claims=tasks)


async def stage(owner, group, world, arm, plan, data, withdraw):
    t = clock()
    snap = publish(owner, group, data)
    require(snap.count == 0 and not approved(owner, snap), "cold restart")
    data["checks"].update(empty=1)
    teach, costs = data["lesson"], data["service"]
    sources, log = [], []
    feedback_start = owner.meter.copy()
    for i, x in enumerate(plan.inputs):
        begin = clock()
        rows = approved(owner, snap)
        query = select(plan, arm, i, rows)
        costs.update(selection_ns=clock()-begin)
        if query is not None:
            require(query not in TEST and not teach["tasks"], "one non-target lesson")
            retire(owner, group, snap, data)
            task = token_hex(32)
            s = clock()
            count, y = await owner.execute("lesson", query, 0, task, simulator(world, query),
                                           approved=True, observe=True)
            teach.update(sdk_ns=clock()-s, tasks=1, reads=count, repeat=count-1)
            data["when"].update({str(i+1): 1})
            data["questions"].update({str(query): 1})
            require(count == 1+y, "S-first lesson")
            sources.append(task)
            stale(owner, snap)
            snap = publish(owner, group, data)
        observe = i in plan.consent
        task = token_hex(32)
        s = clock()
        act = choose(owner, group, snap, x, data)
        costs.update(choice_ns=clock()-s)
        if observe:
            retire(owner, group, snap, data)
        market = simulator(world, x)
        s = clock()
        count, y = await owner.execute("service", x, act, task, market, approved=True,
                                       observe=observe, snapshot=snap)
        costs.update(sdk_ns=clock()-s, tasks=1, reads=count, repeat=count-1,
                     first_d=act, confirmed=int(observe))
        require(1 <= count == len(market.actual) <= 2 and
                market.actual[0] == ("D" if act else "S"), "first or actual read")
        log.append((query, x, act, count, y))
        if observe:
            require(y == (act ^ (count-1)), "confirmed label")
            sources.append(task)
            stale(owner, snap)
            snap = publish(owner, group, data)
        else:
            require(y is None, "unapproved label")
            owner.check(snap)
    rows = approved(owner, snap)
    require(len(rows) == len(sources) == len(plan.consent)+teach["tasks"], "ledger size")
    require(owner.meter["feedback_n"]-feedback_start["feedback_n"] == len(rows), "observer count")
    data["feedback"].update(owner.meter-feedback_start)
    retire(owner, group, snap, data, keep=False)
    if withdraw:
        reset(owner, snap, sources, costs["tasks"]+teach["tasks"], data)
    costs.update(elapsed_ns=clock()-t)
    return tuple(log), tuple(rows)


def audit(world, arm, plan, history):
    # After both epochs have finished, use the public oracle for this audit only.
    log, final = history
    rows = []
    for i, (query, x, act, count, learned) in enumerate(log):
        require(x == plan.inputs[i] and query == select(plan, arm, i, rows), "unexpected lesson")
        if query is not None:
            rows.append((query, answer(world, query)))
        require(act == direct(rows, x), "not the equal-information majority")
        y = answer(world, x)
        require(count == 1+(act != y), "wrong retry charge")
        if i in plan.consent:
            require(learned == y, "observed terminal")
            rows.append((x, y))
        else:
            require(learned is None, "attempted leakage")
    require(tuple(rows) == final, "active evidence")


async def trial(directory, paths, world, arm, plans):
    start = clock()
    histories, result = [], {}
    with opened(directory, *paths, "join") as owner:
        for i, plan in enumerate(plans):
            stats = summary()
            stats.update(lesson=Counter(), when=Counter(), questions=Counter())
            result[str(i+1)] = stats
            native = single(paths[1], stats["shutdown"]) if arm != "hand" else nullcontext()
            with native as group:
                histories.append(await stage(owner, group, world, arm, plan, stats, i == 0))
        require(owner.db.execute("SELECT count(*),sum(done) FROM claim").fetchone() ==
                (sum(len(p.inputs)+r["lesson"]["tasks"] for p, r in zip(plans, result.values())),)*2,
                "lost service")
    result["total_ns"] = clock()-start
    for plan, history in zip(plans, histories, strict=True):
        audit(world, arm, plan, history)
    return result, histories


def difference(a, b):
    diff = a-b
    return dict(net=diff, improved=int(diff > 0), equal=int(diff == 0), lost=int(diff < 0),
                gains={str(diff): 1})


async def replay(root, paths):
    t = clock()
    plans = primary()
    prep = clock()-t
    totals, pairs = {}, {}
    for i, world in enumerate(WORLDS):
        k = i % len(ARMS)
        order = ARMS[k:]+ARMS[:k]
        histories, prices = {}, {}
        for arm in (order if (i//4) % 2 == 0 else order[::-1]):
            with TemporaryDirectory(dir=root) as tmp:
                result, histories[arm] = await trial(Path(tmp), paths, world, arm, plans)
            add(totals.setdefault(arm, {}), result)
            row = {p: result[p]["lesson"].get("reads", 0)+result[p]["service"]["reads"]
                   for p in ("1", "2")}
            prices[arm] = dict(row, both=sum(row.values()))
        require(histories["option"] == histories["hand"], "hand rule mismatch")
        for arm in ("natural", "fixed"):
            for section in ("1", "2", "both"):
                item = difference(prices[arm][section], prices["option"][section])
                add(pairs.setdefault(arm+"_"+section, {}), item)
    for arm, result in totals.items():
        for j, plan in enumerate(plans, 1):
            row = result[str(j)]
            cost, paid, questions = plan.values["option" if arm == "hand" else arm]
            require(row["lesson"].get("tasks", 0) == questions and
                    row["lesson"].get("reads", 0) == paid and
                    row["service"]["repeat"] == cost-paid, "optimal cost")
    return dict(prep_ns=prep, arms=totals, pairs=pairs)


def run(*programs):
    require(version("openai-agents") == "0.28.0", "SDK version")
    start = clock()
    with TemporaryDirectory() as tmp, offline():
        result = asyncio.run(replay(tmp, tuple(map(Path, programs))))
    return dict(elapsed_ns=clock()-start, **result)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":")))
