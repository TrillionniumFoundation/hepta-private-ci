"""Isolated SDK run. Each feedback grant is distinct from the service admission."""
import asyncio
from collections import Counter, defaultdict
from contextlib import ExitStack, contextmanager
from importlib.metadata import version
import json
from pathlib import Path
from secrets import token_hex
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

from host.native_cell.exercise import offline
from stream_owner import require
from ...panel import simulator
from ...tree import answer
from ..port import session
from .ledger import opened
from .policy import ARMS, MAIN, MASKS, Policy, UNIVERSE, WORLDS, questions, restrict
from .theory import blocks, demos, rollout, summary


@contextmanager
def loaded(ledger, meter):
    start = clock()
    stamp = ledger.compile()
    meter.update(compiles=1, weights=len(stamp.bundle.weights),
                 manifest_bytes=len(stamp.bundle.manifest), compile_ns=clock()-start)
    with session(ledger.binary, stamp.bundle, lambda: ledger.check(stamp), meter) as f:
        yield stamp, f


async def withdrawal(ledger, arm, initial, labels, task, env, meter):
    start = clock()
    with loaded(ledger, meter) as (previous, f):
        all_data = initial+labels
        expected = Policy(arm.mode, all_data)
        require(previous.count == len(all_data) and previous.bundle.weights == expected.weights(),
                "complete support")
        require(f(MAIN[0], "before") == 2*expected.predict(MAIN[0])-1, "last update")
        ledger.retract(task)
        try:
            f(MAIN[0], "before")
        except ValueError as error:
            require(str(error) == "retired readout", "unexpected refusal")
        else:
            raise ValueError("obsolete prediction")
        meter.update(blocked=1)
    with loaded(ledger, meter) as (current, f):
        clean = Policy(arm.mode, initial+labels[1:])
        require(current.count == len(all_data)-1 and current.bundle.weights == clean.weights()
                and current.bundle.stamp != previous.bundle.stamp, "fresh filtered support")
        changed = current.bundle.weights != previous.bundle.weights
        for x in MAIN:
            require(f(x, "after") == 2*clean.predict(x)-1, "retained replay")
            meter.update(flips=int(clean.predict(x) != expected.predict(x)))
        trial = simulator(env, MAIN[0])
        try:
            await ledger.execute("service", MAIN[0], clean.predict(MAIN[0]), task, trial, approved=True,
                                 observe=True, snapshot=current)
        except ValueError as error:
            require(str(error) == "task already reserved" and not trial.actual, "no repeat")
        else:
            raise ValueError("duplicate call")
        meter.update(rebuilt=1, changed=int(changed), repeats_blocked=1)
    meter.update(total_ns=clock()-start)


async def single(folder, paths, env, arm, meters):
    start = clock()
    with opened(folder, *paths, arm.mode) as host:
        meters["setup"].update(host_ns=clock()-start)
        initial = []
        labels = []
        state = UNIVERSE
        prep = clock()
        if arm.warm:
            while questions()[state] is not None:
                q = questions()[state]
                count, y = await host.execute("lesson", q, 0, token_hex(32), simulator(env, q),
                                              approved=True, observe=True)
                require(len(initial) < 7 and y == count-1, "lesson")
                initial.append((q, y))
                state = restrict(state, q, y)
        fees = sum(1+y for _, y in initial)
        meters["teaching"].update(reads=fees, demos=len(initial), total_ns=clock()-prep)
        decisions, misses = [], []
        before = clock()
        reads = 0
        with ExitStack() as runner:
            for i, x in enumerate(MAIN):
                if arm.online or not i:
                    runner.close()
                    snapshot, predict = runner.enter_context(loaded(host, meters["native"]))
                    require(snapshot.count == len(initial)+len(labels), "strictly prior evidence")
                action = int(predict(x, "query") > 0)
                decisions.append(action)
                task = token_hex(32)
                if not i:
                    first_task = task
                # Construct a fresh simulator only after the decision has been frozen.
                t = clock()
                count, y = await host.execute("service", x, action, task, simulator(env, x),
                                              approved=True, observe=arm.online, snapshot=snapshot)
                meters["service"].update(terminal_ns=clock()-t)
                require((y is not None) == arm.online, "observation policy")
                if arm.online:
                    labels.append((x, y))
                    try:
                        host.check(snapshot)
                    except ValueError as error:
                        require(str(error) == "retired readout", "wrong epoch error")
                    else:
                        raise ValueError("version not retired after observation")
                    meters["service"].update(invalidated=1)
                reads += count
                misses.append(count-1)
        meters["service"].update(total_ns=clock()-before)
        # Only the evaluator reads the truth matrix. All actions are now fixed.
        all_truth = [(x, answer(env, x)) for x in MAIN]
        require(initial == (demos(env) if arm.warm else [])
                and labels == (all_truth if arm.online else [])
                and decisions == rollout(arm.mode, initial, all_truth, arm.online)
                and misses == [int(y != a) for a, (_, y) in zip(decisions, all_truth)],
                "independent replay")
        total = meters["total"]
        total.update(worlds=1, tasks=len(MAIN), demos=len(initial), teacher_reads=fees,
                     service_reads=reads, errors=sum(misses), reads=reads+fees)
        total.update({"block_"+str(i): value for i, value in enumerate(blocks(misses))})
        total["worst_service"] = max(total["worst_service"], reads)
        total["worst_total"] = max(total["worst_total"], reads+fees)
        require(host.meter["feedback_n"] == len(labels)+len(initial), "feedback count")
        meters["feedback"].update(host.meter)
        if arm.online:
            await withdrawal(host, arm, initial, labels, first_task, env, meters["withdrawal"])


async def execute(directory, paths):
    data = {arm.name: defaultdict(Counter) for arm in ARMS}
    subset = [world for world in WORLDS if world[0] in MASKS[::5]]
    require(len(subset) == 24, "prescribed subset")
    for j, env in enumerate(subset):
        offset = j % len(ARMS)
        for arm in ARMS[offset:]+ARMS[:offset]:
            with TemporaryDirectory(dir=directory) as child:
                await single(Path(child), paths, env, arm, data[arm.name])
    for arm in ARMS:
        target = summary(arm, subset, MAIN, with_credit=False)["total"]
        row = data[arm.name]
        require(row["total"] == target and row["native"]["query_n"] == 984,
                "cost or deployment mismatch")
    return data


def run(*args):
    require(version("openai-agents") == "0.28.0", "offline SDK")
    paths = tuple(Path(a) for a in args)
    start = clock()
    with TemporaryDirectory() as temp, offline():
        questions()
        prep = clock()-start
        data = asyncio.run(execute(temp, paths))
    return dict(sdk=version("openai-agents"), elapsed_ns=clock()-start, solve_ns=prep, runs=data)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":")))
