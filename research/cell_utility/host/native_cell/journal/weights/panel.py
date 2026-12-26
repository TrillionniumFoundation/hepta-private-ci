"""Balanced finite synthetic exam with actual, separately approved SDK reads."""
import asyncio
from collections import Counter
from importlib.metadata import version
from itertools import product
import json
from pathlib import Path
from secrets import token_hex
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as wall

from host import SHADOW
from host.native_cell.exercise import offline
from prefix import root
from stream_owner import require
from ..bridge import advance, opened
from ..execute import Fixture
from .codec import COLD, Program, pack, score, words
from .lifecycle import checks, lesson
from .registry import Registry, serve
from .restart import restart

ARMS = ("protected", "unprotected", "frozen", "fixed_d", "pooled", "partitioned", "table")


def prepare_controls(folder, state, program, cell, table, totals):
    start = wall()
    updates = sorted((i, 1 if label == "D" else -1) for i, label in table.items())
    direct = program.edit(COLD, updates, protect=True, group="joint")
    require(state.weights == direct, "joint and sequential equality")
    loose = program.edit(COLD, updates, protect=False, group="unprotected")
    require(score(state.weights, 0) == score(COLD, 0), "protect background")
    require(words(loose)[-1] == -1024 + 512*sum(s > 0 for _, s in updates), "shared bias")
    totals["prepare"].update(rebuild_and_loose_ns=wall()-start,
                             changed_words=sum(a != b for a, b in zip(words(direct), words(COLD))),
                             unprotected_changed_zero_action=int(score(loose, 0) >= 0),
                             unprotected_changed_zero_output=int(score(loose, 0) != score(COLD, 0)))

    def history(key, votes, slot=0):
        generation = root([state.stamp.source, key, slot])
        path = folder/generation
        result = advance(cell, path, generation, votes, totals[key])
        totals[key].update(bytes=sum(p.stat().st_size for p in path.iterdir()))
        return result["decision"]

    pooled = history("pooled", "".join(table[i] for i in range(1, 4)))
    partitioned = [history("partitioned", table.get(i, ""), i) for i in range(4)]
    require(partitioned == [table.get(i, "S") for i in range(4)], "independent memories")
    return pack(state.stamp, loose), pack(state.stamp, COLD), pooled, partitioned


async def world(path, worker, cell, head, assignments, totals, results):
    program = Program(head)
    with opened(path/"experiment.sqlite", worker, cell, create=True) as owner:
        registry = Registry(owner, program, create=True)
        reader = registry.allow(SHADOW, 0, approved=True)
        start = wall()
        registry.publish(reader)
        for index, winner in enumerate(assignments, 1):
            _, state, calls = await lesson(registry, reader, index, winner)
            totals["teaching"].update(tasks=1, calls=calls)
        totals["teaching"].update(wall_ns=wall()-start)
        totals["teacher_native"].update(owner.meter)
        answers, costs = restart(registry, reader, state)
        totals["restart_native"].update(costs.pop("native"))
        totals["restart"].update(costs)
        stamp, _, observations, _ = registry.training(reader)
        require(stamp == state.stamp, "arm setup")
        table = {i: "D" if sign > 0 else "S" for i, sign in observations}
        loose, frozen, pooled, separate = prepare_controls(path, state, program, cell, table, totals)
        require(answers == separate, "restart matched independent local rule")
        totals["prepare"].update(manifest_bytes=len(state.manifest), weights_bytes=len(state.weights))

        def predict(arm, context):
            registry.current(reader, state)
            if arm == "protected":
                return registry.decide(reader, state, context)
            if arm in ("unprotected", "frozen"):
                return program.read(loose if arm == "unprotected" else frozen,
                                    context, group=arm+"_read")
            if arm == "pooled":
                return pooled
            if arm == "partitioned":
                return separate[context]
            if arm == "table":
                return table.get(context, "S")
            require(arm == "fixed_d", "unknown method")
            return "D"

        for background in ("S", "D"):
            for context in range(4):
                for arm in (ARMS if background == "S" else ARMS[::-1]):
                    begin = wall()
                    action = predict(arm, context)
                    after = wall()
                    truth = background if context == 0 else assignments[context-1]
                    market = Fixture(truth)
                    log = await serve(registry, reader, state, token_hex(32), market, action,
                                      approved=True)
                    end = wall()
                    require(log.endswith("Y") and market.actual[0] == action
                            and len(log) == 1+int(action != truth), "actual calls")
                    results[background][arm].update(tasks=1, reads=len(log),
                        one=int(len(log) == 1), completed=int(log.endswith("Y")),
                        taught_miss=int(context > 0 and action != truth),
                        background_miss=int(context == 0 and action != truth),
                        predict_ns=after-begin, whole_ns=end-begin)
        totals["weights_native"].update(program.meter)


async def exercise(folder, worker, cell, head):
    require(version("openai-agents") == "0.28.0", "SDK pin")
    started = wall()
    test = await checks(folder, worker, cell, head)
    lifecycle_ns = wall()-started
    totals = {k: Counter() for k in ("teaching", "teacher_native", "weights_native",
              "restart", "restart_native", "prepare", "pooled", "partitioned")}
    stats = {state: {arm: Counter() for arm in ARMS} for state in ("S", "D")}
    for index, assignments in enumerate(product(("S", "D"), repeat=3)):
        path = folder/str(index)
        path.mkdir(mode=0o700)
        await world(path, worker, cell, head, assignments, totals, stats)
    return dict(sdk=version("openai-agents"), lifecycle=test, lifecycle_ns=lifecycle_ns,
                program_bytes=head.stat().st_size, totals=totals, arms=stats)


def run(worker, cell, head):
    start = wall()
    with TemporaryDirectory() as folder, offline():
        data = asyncio.run(exercise(Path(folder), Path(worker), Path(cell), Path(head)))
    return dict(whole_ns=wall()-start, **data)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, indent=2))
