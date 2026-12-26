"""Offline execution. Reuse only an identical tree with identical parameters."""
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
from ......bridge import opened
from .....codec import digest
from ...gate import Host
from ...panel import simulator
from ...tree import outcomes
from ..port import pack
from .classes import KINDS
from .optimize import schedule
from .port import session


def signature(plan):
    if plan.query is None:
        return plan.head.encode()
    return plan.query, tuple(signature(child) for child in plan.children)


async def one(tmp, paths, plan, environment, meters):
    teacher, journal, binary = paths
    with opened(tmp/"host.sqlite", teacher, journal, create=True) as owner:
        start = clock()
        host = Host(owner, binary, 6, approved=True)
        meters["setup"].update(host_ns=clock()-start)
        path = []
        lesson = meters["lesson"]
        before = clock()
        while plan.query is not None:
            x = plan.query
            require(x not in host.teachers and len(path) < 7, "teaching gate")
            _, sign = await host.lesson(x, simulator(environment, x), approved=True)
            answer = int(sign > 0)
            path.append((x, answer))
            plan = plan.children[answer]
        host.freeze()
        charge = sum(1+b for _, b in path)
        lesson.update(worlds=1, demos=len(path), reads=charge, teaching_ns=clock()-before)
        lesson["worst_reads"] = max(lesson["worst_reads"], charge)
        lesson["worst_demos"] = max(lesson["worst_demos"], len(path))
        meters["statistics"].update(owner.meter)
        require(digest(binary.read_bytes()) == host.code, "worker changed")
        encode = clock()
        raw = plan.head.encode()
        bundle = pack(host.stamp, raw)
        host.issue("leaf", bundle)
        meters["model"].update(weights=len(raw), manifests=len(bundle.manifest),
                               encode_ns=clock()-encode)
        meters["chosen"][KINDS[plan.method]] += 1
        guard = lambda: host.check("leaf", bundle)
        service = meters["service"]
        with session(binary, bundle, guard, meters["native"]) as predict:
            for x, y in path:
                require(predict(x, "support") == 2*y-1, "teaching mismatch")
            for x in range(64):
                if not 3 <= x.bit_count() <= 5:
                    continue
                start = clock()
                decision = predict(x, "query")
                mid = clock()
                require(decision == 2*plan.head.predict(x)-1, "reference mismatch")
                ready = clock()
                calls = await host.serve(x, decision, token_hex(32),
                                         simulator(environment, x), approved=True)
                end = clock()
                service.update(tasks=1, reads=calls, errors=calls-1, done=1,
                               decision_ns=mid-start, reference_ns=ready-mid,
                               host_service_ns=end-ready, total_ns=end-start)


async def execute(tmp, paths, plans):
    signatures, aliases, runs = {}, {}, {}
    for key, policy in plans.items():
        identity = signature(policy)
        if identity in signatures:
            aliases[key] = signatures[identity]
        else:
            signatures[identity] = key
            runs[key] = defaultdict(Counter)
    names = tuple(runs)
    for i, environment in enumerate(outcomes(6)):
        offset = i % len(names)
        for label in names[offset:]+names[:offset]:
            with TemporaryDirectory(dir=tmp) as child:
                await one(Path(child), paths, plans[label], environment, runs[label])
    for label, policy in plans.items():
        row = runs[aliases.get(label, label)]
        lesson, service, native = row["lesson"], row["service"], row["native"]
        require((service["errors"], lesson["reads"], lesson["demos"]) == tuple(policy.value),
                "cost audit")
        require(service["done"] == 4920 == native["query_n"]
                and service["reads"] == 4920+service["errors"]
                and native["support_n"] == lesson["demos"] == row["statistics"]["teacher_processes"]
                and native["loads"] == 120 and native["load_sent"] == 1024*120,
                "execution audit")
    return dict(runs=runs, aliases=aliases)


def run(*args):
    require(version("openai-agents") == "0.28.0", "pinned SDK")
    paths = tuple(Path(a) for a in args)
    start = clock()
    with TemporaryDirectory() as tmp, offline():
        plans, results, fixed = schedule()
        prep = clock()-start
        answer = asyncio.run(execute(tmp, paths, plans))
    return dict(**answer, optimization=results, fixed=fixed, prep_ns=prep, elapsed_ns=clock()-start,
                sdk=version("openai-agents"))


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), separators=(",", ":"), sort_keys=True))
