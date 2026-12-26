"""Finite replay of fixed action and price criteria. The host owns each simulated call."""
import asyncio
from collections import Counter, defaultdict
from importlib.metadata import version
import json
from pathlib import Path
from secrets import token_hex
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

from host.native_cell.exercise import offline
from stream_owner import require
from .....bridge import opened
from ....codec import digest
from ..gate import Host
from ..panel import simulator
from .model import bit, choose
from .port import pack, session
from .prices import Reuse


def schedule(engine):
    specs = [(7, None, "action7"), (7, 1, "price7"), (7, 2, "twice7")]
    if engine.n == 6:
        specs.append((8, None, "action8"))
    work = {}
    aliases = {}
    for d, h, label in specs:
        start = clock()
        line, nodes, _ = engine.tree(d, h)
        same = next((key for key in work if work[key][1] == nodes), None)
        if same:
            require(work[same][0] == line, "same policy has different charge")
            aliases[label] = same
        else:
            work[label] = line, nodes, clock()-start
    return work, aliases


async def one(tmp, paths, engine, nodes, environment, meters):
    teacher, journal, binary = paths
    with opened(tmp/"host.sqlite", teacher, journal, create=True) as owner:
        start = clock()
        host = Host(owner, binary, engine.n, approved=True)
        meters["setup"].update(host_ns=clock()-start)
        state = engine.universe
        path = []
        lesson = meters["lesson"]
        before = clock()
        while nodes[state] is not None:
            q = nodes[state]
            require(q in engine.menu and q not in host.teachers, "teaching menu")
            _, sign = await host.lesson(q, simulator(environment, q), approved=True)
            response = int(sign > 0)
            path.append((q, response))
            state = engine.split(state, q)[response]
            require(state, "inconsistent answer")
        host.freeze()
        cost = sum(1+b for _, b in path)
        lesson.update(worlds=1, demos=len(path), reads=cost, teaching_ns=clock()-before)
        lesson["worst_reads"] = max(lesson["worst_reads"], cost)
        lesson["worst_demos"] = max(lesson["worst_demos"], len(path))
        meters["statistics"].update(owner.meter)
        require(digest(binary.read_bytes()) == host.code, "worker changed")
        build = clock()
        candidates = engine.candidates(state)
        raw, selection = choose(engine.n, candidates, path, engine.targets)
        bundle = pack(host.stamp, raw)
        host.issue("leaf", bundle)
        meters["model"].update(weights=len(raw), manifests=len(bundle.manifest),
                               encode_ns=clock()-build)
        meters["chosen"][selection] += 1
        guard = lambda: host.check("leaf", bundle)
        service = meters["service"]
        with session(binary, bundle, guard, meters["native"]) as predict:
            for x, y in path:
                require(predict(x, "support") == 2*y-1, "incompatible with teaching")
            for x in engine.targets:
                start = clock()
                guard()
                decision = predict(x, "query")
                guard()
                mid = clock()
                # Paired reference prediction. It cannot see the fixture outcome.
                expected = 2*bit(candidates, x)-1
                require(decision == expected, "model differs from direct vote")
                ready = clock()
                calls = await host.serve(x, decision, token_hex(32),
                                         simulator(environment, x), approved=True)
                end = clock()
                service.update(tasks=1, reads=calls, errors=calls-1, done=1,
                               decision_ns=mid-start, paired_vote_ns=ready-mid,
                               host_service_ns=end-ready, total_ns=end-start)
        require(environment in candidates, "teacher terminal disagrees with chosen leaf")


async def dimension(tmp, paths, n):
    start = clock()
    engine = Reuse(n)
    work, aliases = schedule(engine)
    build_ns = clock()-start
    report = {label: defaultdict(Counter) for label in work}
    keys = tuple(work)
    for index, environment in enumerate(engine.hypotheses):
        shift = index % len(keys)
        for label in keys[shift:]+keys[:shift]:
            with TemporaryDirectory(dir=tmp) as child:
                await one(Path(child), paths, engine, work[label][1], environment, report[label])
    base = len(engine.hypotheses)*len(engine.targets)
    for label, costs in report.items():
        lesson = costs["lesson"]
        service = costs["service"]
        line, _, solve = work[label]
        require((service["errors"], lesson["reads"], lesson["demos"]) == tuple(line),
                "measured cost differs from tree")
        require(service["done"] == base == costs["native"]["query_n"]
                and service["reads"] == base+line.errors
                and costs["statistics"]["teacher_processes"] == line.demos
                and costs["native"]["support_n"] == line.demos, "missing service or feedback")
        costs["setup"].update(tree_ns=solve)
    return dict(aliases=aliases, runs=report, solve_ns=build_ns, total_ns=clock()-start)


def run(*args):
    require(version("openai-agents") == "0.28.0", "pinned SDK")
    paths = tuple(Path(a) for a in args)
    start = clock()
    with TemporaryDirectory() as tmp, offline():
        data = {n: asyncio.run(dimension(tmp, paths, n)) for n in (5, 6)}
    return dict(elapsed_ns=clock()-start, sdk=version("openai-agents"), dimensions=data)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":")))
