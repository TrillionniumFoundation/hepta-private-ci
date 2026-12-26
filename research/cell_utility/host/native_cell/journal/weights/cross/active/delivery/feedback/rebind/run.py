"""Cold publication, full persistent publication and same-weight rebinding."""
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
from typing import NamedTuple

from host.native_cell.exercise import offline
from stream_owner import require
from ....panel import simulator
from ....tree import answer
from ..ledger import opened
from ..policy import MAIN, MASKS, UNIVERSE, WORLDS, Policy, questions, restrict
from ..reserve.run import reference
from ..reserve.theory import Filter, decide
from ..theory import demos, rollout
from .incremental import Paired
from .port import counter, group


class Served(NamedTuple):
    owner: object
    workers: object
    builder: object
    current: object
    support: list
    events: dict
    decisions: list


def summary():
    return dict(service=Counter(), feedback=Counter(), execution=defaultdict(counter),
                final=defaultdict(counter), withdrawal=defaultdict(counter),
                checks=Counter(), shutdown=defaultdict(counter))


def stale(owner, snapshot):
    try:
        owner.check(snapshot)
    except ValueError as error:
        require(str(error) == "retired readout", "retirement reason")
    else:
        raise ValueError("obsolete publication")


async def perform(owner, workers, builder, env, warm, spare, meters):
    initial = []
    t = clock()
    state = UNIVERSE
    if warm:
        while questions()[state] is not None:
            x = questions()[state]
            count, y = await owner.execute("lesson", x, 0, token_hex(32), simulator(env, x),
                                           approved=True, observe=True)
            require(count == 1+y and len(initial) < 7, "lesson")
            initial.append((x, y))
            state = restrict(state, x, y)
    info = meters["service"]
    info.update(lesson_ns=clock()-t, demos=len(initial), teacher_reads=sum(1+y for _, y in initial))
    live = Filter(initial)
    log, choices = {}, []
    started = clock()
    normal = meters["execution"]
    snap, kind = builder.compile(owner, workers, normal)
    require(kind == "first", "first publication")
    for i, x in enumerate(MAIN):
        ask = live.ask(x, spare)
        regular = live.ask(x, False)
        require(snap.count == len(initial)+len(log), "effective support")
        action = workers.read(owner, snap, x, normal)
        require(action == decide(live.zero, x), "wrong decision")
        if ask:
            # End inference before the terminal can change the license set.
            workers.retire(owner, snap, normal, permit_hold=True)
        task = token_hex(32)
        start = clock()
        calls, y = await owner.execute("service", x, action, task, simulator(env, x),
                                       approved=True, observe=ask, snapshot=snap)
        info.update(sdk_ns=clock()-start, tasks=1, reads=calls)
        choices.append((action, calls))
        if not ask:
            require(y is None, "unobserved")
            owner.check(snap)
            continue
        require(y is not None, "missing terminal")
        log[i] = task, x, y
        stale(owner, snap)
        live.record(x, y)
        info.update(confirmed=1, changed=int(regular), unchanged=int(not regular))
        final = i+1 == len(MAIN)
        start = clock()
        snap, kind = builder.compile(owner, workers, meters["final"] if final else normal)
        require(kind == ("changed" if regular else "same"), "weight change mismatch")
        if final:
            info.update(last_refresh=1, last_ns=clock()-start)
    info.update(worlds=1, paired_ns=clock()-started)
    require(owner.meter["feedback_n"] == len(log)+len(initial), "feedback count")
    meters["feedback"].update(owner.meter)
    return Served(owner, workers, builder, snap, initial, log, choices)


async def audit(env, pair, scores):
    # The scoring fixture is not consulted for selection until both hosts finish.
    labels = [(x, answer(env, x)) for x in MAIN]
    ordinary, backup = pair["ordinary"], pair["reserve"]
    require(ordinary.support == backup.support
            and (not ordinary.support or ordinary.support == demos(env)), "matching lessons")
    forecast = rollout("vote", ordinary.support, labels, True)
    expected = [(a, 1+int(y != a)) for a, (_, y) in zip(forecast, labels)]
    require(expected == ordinary.decisions == backup.decisions, "paired trials")
    full = reference(ordinary.support, labels, range(len(labels)))
    small = reference(ordinary.support, labels, ordinary.events)
    selection = max(ordinary.events, key=lambda i: (small.without[i].bit_count()
                    - full.without[i].bit_count(), -i), default=None)
    for name, sample in pair.items():
        owner, workers, builder = sample.owner, sample.workers, sample.builder
        old = sample.current
        checks, phase = scores[name]["checks"], scores[name]["withdrawal"]
        workers.read(owner, old, MAIN[0], phase)
        checks.update(final=1)
        if selection is None:
            checks.update(no_candidate=1)
            continue
        task, x0, _ = sample.events[selection]
        retained = [row[1:] for i, row in sample.events.items() if i != selection]
        t = clock()
        workers.retire(owner, old, phase, permit_hold=True)
        builder.incremental.clear()
        owner.retract(task)
        stale(owner, old)
        stamp, kind = builder.compile(owner, workers, phase, withdrawal=True)
        require(stamp.bundle.stamp.source != old.bundle.stamp.source
                and stamp.bundle.pin != old.bundle.pin, "source not retired")
        clean = Policy("vote", sample.support+retained)
        require(stamp.count == old.count-1 and stamp.bundle.weights == clean.weights(),
                "retained permissions")
        target = full if name == "reserve" else small
        require(clean.state == target.without[selection], "unexpected posterior")
        for x in MAIN:
            require(workers.read(owner, stamp, x, phase) == clean.predict(x), "shadow")
        unusable = simulator(env, x0)
        try:
            await owner.execute("service", x0, clean.predict(x0), task, unusable, approved=True,
                                observe=True, snapshot=stamp)
        except ValueError as error:
            require(str(error) == "task already reserved" and not unusable.actual, "replay")
        else:
            raise ValueError("repeated dispatch")
        checks.update(withdrawals=1, blocked=1, same=int(kind == "same"),
                      changed=int(kind == "changed"), shadow=len(MAIN), elapsed_ns=clock()-t)


async def execute(tmp, paths):
    result = {}
    binary = paths[1]
    for warm, key in ((False, "cold_start"), (True, "prior")):
        scores = {k: summary() for k in ("ordinary", "reserve")}
        for i, env in enumerate(w for w in WORLDS if w[0] in MASKS[::5]):
            with ExitStack() as stack:
                pair = {}
                for spare in ((False, True) if i % 2 == 0 else (True, False)):
                    name = "reserve" if spare else "ordinary"
                    folder = Path(stack.enter_context(TemporaryDirectory(dir=tmp)))
                    owner = stack.enter_context(opened(folder, *paths, "vote"))
                    workers = stack.enter_context(group(binary, i, scores[name]["shutdown"]))
                    pair[name] = await perform(owner, workers, Paired(i), env, warm,
                                               spare, scores[name])
                await audit(env, pair, scores)
        result[key] = scores
    return result


def run(*args):
    require(version("openai-agents") == "0.28.0", "SDK")
    paths = tuple(Path(a) for a in args)
    start = clock()
    with TemporaryDirectory() as tmp, offline():
        questions()
        prep_ns = clock()-start
        scores = asyncio.run(execute(tmp, paths))
    return dict(elapsed_ns=clock()-start, solve_ns=prep_ns, scores=scores)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":")))
