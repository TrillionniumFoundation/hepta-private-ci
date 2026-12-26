"""Paired SDK execution only for complete, immediate service feedback."""
import asyncio
from collections import Counter, defaultdict
from contextlib import ExitStack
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
from ..ledger import opened
from ..policy import MAIN, MASKS, Policy, SUPPORT, UNIVERSE, WORLDS, questions, restrict
from ..run import loaded
from ..theory import demos, rollout


def divided(state, x):
    yes = state & SUPPORT[x]
    return bool(yes and yes != state)


async def retract(host, target, initial, log, env, stats):
    start = clock()
    keep = initial+[(x, v) for _, x, v in log]
    with loaded(host, stats) as (before, forecast):
        prior = Policy("vote", keep)
        require(before.bundle.weights == prior.weights() and before.count == len(keep),
                "final evidence")
        require(forecast(MAIN[0], "before") == 2*prior.predict(MAIN[0])-1, "pre-withdrawal")
        if target is None:
            stats.update(unavailable=1)
        else:
            key, x0 = target
            host.retract(key)
            try:
                forecast(x0, "before")
            except ValueError as error:
                require(str(error) == "retired readout", "wrong failure")
            else:
                raise ValueError("no retirement")
            stats.update(blocked=1)
    result = None
    if target is not None:
        valid = initial+[(x, v) for key, x, v in log if key != target[0]]
        clean = Policy("vote", valid)
        with loaded(host, stats) as (fresh, predict):
            require(fresh.count == len(keep)-1 and fresh.bundle.stamp != before.bundle.stamp
                    and fresh.bundle.weights == clean.weights(), "reconstruction")
            replay = tuple(predict(x, "after") > 0 for x in MAIN)
            require(replay == tuple(bool(clean.predict(x)) for x in MAIN), "shadow decisions")
            fixture = simulator(env, x0)
            try:
                await host.execute("service", x0, clean.predict(x0), target[0], fixture,
                                   approved=True, observe=True, snapshot=fresh)
            except ValueError as error:
                require(str(error) == "task already reserved" and not fixture.actual,
                        "task reservation")
            else:
                raise ValueError("unexpected second dispatch")
            stats.update(duplicates_blocked=1, old_size=prior.state.bit_count(),
                         new_size=clean.state.bit_count(),
                         changed=int(before.bundle.weights != fresh.bundle.weights),
                         shifts=sum(v != prior.predict(x) for x, v in zip(MAIN, replay)))
            result = clean.state, fresh.bundle.weights, replay
    stats.update(total_ns=clock()-start)
    return prior.state, before.bundle.weights, result


async def one(directory, paths, env, warm, selective, stats):
    start = clock()
    with opened(directory, *paths, "vote") as host:
        stats["setup"].update(host_ns=clock()-start)
        teaching = clock()
        initial = []
        state = UNIVERSE
        if warm:
            while questions()[state] is not None:
                x = questions()[state]
                calls, value = await host.execute("lesson", x, 0, token_hex(32), simulator(env, x),
                                                  approved=True, observe=True)
                require(calls == 1+value and len(initial) < 7, "lesson")
                state = restrict(state, x, value)
                initial.append((x, value))
        stats["teaching"].update(demos=len(initial), reads=sum(1+v for _, v in initial),
                                 total_ns=clock()-teaching)
        target, refresh = None, True
        actions, log, causes = [], [], []
        service = clock()
        with ExitStack() as runner:
            for x in MAIN:
                if refresh:
                    runner.close()
                    snapshot, predict = runner.enter_context(loaded(host, stats["native"]))
                    require(snapshot.count == len(initial)+len(log), "approved inputs")
                # This choice cannot use the coming terminal or the hidden state.
                start_decision = clock()
                informative = divided(state, x)
                observe = not selective or informative
                action = int(predict(x, "query") > 0)
                task = token_hex(32)
                if informative and target is None:
                    target = task, x
                causes.append((state, x, informative))
                mid = clock()
                count, label = await host.execute("service", x, action, task, simulator(env, x),
                                                  approved=True, observe=observe, snapshot=snapshot)
                actions.append((action, count))
                stats["service"].update(decide_ns=mid-start_decision, sdk_ns=clock()-mid)
                if observe:
                    require(label is not None, "missing approval")
                    updated = restrict(state, x, label)
                    require((updated != state) == informative, "unnecessary observation marked useful")
                    state = updated
                    log.append((task, x, label))
                    try:
                        host.check(snapshot)
                    except ValueError as error:
                        require(str(error) == "retired readout", "version")
                    else:
                        raise ValueError("old approval still active")
                else:
                    require(label is None, "unapproved label")
                    host.check(snapshot)
                refresh = observe
        stats["service"].update(worlds=1, tasks=len(actions), applications=len(log),
                                informative=sum(i for _, _, i in causes),
                                reads=sum(c for _, c in actions), total_ns=clock()-service)
        stats["feedback"].update(host.meter)
        require(host.meter["feedback_n"] == len(initial)+len(log), "unit count")
        # Post-run audit; no labels used for selection.
        labels = [(x, answer(env, x)) for x in MAIN]
        reference = rollout("vote", initial, labels, True)
        require(initial == (demos(env) if warm else []) and
                actions == [(a, 1+int(a != y)) for a, (_, y) in zip(reference, labels)],
                "unintended behavior")
        old, weights, new = await retract(host, target, initial, log, env, stats["withdrawal"])
        return actions, causes, old, weights, new


def paired(a, b, counts):
    require(a[:4] == b[:4], "different decisions, support or weights")
    counts.update(worlds=1, tasks=len(a[0]))
    if a[-1] is None:
        require(b[-1] is None, "different withdrawal scope")
        counts.update(unavailable=1)
        return
    s, w, y = a[-1]
    t, v, z = b[-1]
    require((s & t) == s, "sparse knowledge became stronger")
    counts.update(pairs=1, less_evidence=int(s != t), extra=t.bit_count()-s.bit_count(),
                  different_weights=int(w != v), changed_worlds=int(y != z),
                  mismatches=sum(i != j for i, j in zip(y, z, strict=True)))


async def execute(folder, paths):
    data = {}
    worlds = [w for w in WORLDS if w[0] in MASKS[::5]]
    for warm in (False, True):
        runs = {k: defaultdict(Counter) for k in ("dense", "select")}
        counts = Counter()
        for i, env in enumerate(worlds):
            outcomes = {}
            for selective in ((False, True) if i % 2 == 0 else (True, False)):
                label = "select" if selective else "dense"
                with TemporaryDirectory(dir=folder) as tmp:
                    outcomes[label] = await one(Path(tmp), paths, env, warm, selective, runs[label])
            paired(outcomes["dense"], outcomes["select"], counts)
        data["prior" if warm else "cold"] = dict(runs=runs, comparison=counts)
    return data


def run(*args):
    require(version("openai-agents") == "0.28.0", "pinned SDK")
    paths = tuple(Path(a) for a in args)
    start = clock()
    with TemporaryDirectory() as tmp, offline():
        questions()
        prep = clock()-start
        data = asyncio.run(execute(tmp, paths))
    return dict(sdk=version("openai-agents"), elapsed_ns=clock()-start, solve_ns=prep, pairs=data)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":")))
