"""Finite synthetic worlds. Only the service and post-decision accounting know the truth."""
import asyncio
from collections import Counter, defaultdict
from contextlib import ExitStack
from importlib.metadata import version
from itertools import product
import json
from pathlib import Path
from secrets import token_hex
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as wall

from host.native_cell.exercise import offline
from stream_owner import require
from ...bridge import opened
from ...execute import Fixture
from ..codec import digest
from .fit import PREFIX, NATIVE, RULES, infer, train, rules
from .gate import Host
from .port import session, pack

FAMILIES = ("any", "one", "parity")
SCORE = tuple(x for x in range(32) if x.bit_count() >= 3)
MASKS = tuple(x for x in range(32) if x.bit_count() == 3)
ARMS = NATIVE+RULES


def market(mask, direction, family, x):
    count = (x & mask).bit_count()
    toggle = {"any": count > 0, "one": count == 1, "parity": count % 2 == 1}[family]
    return Fixture("D" if direction ^ toggle else "S")


def timer():
    return defaultdict(Counter)


def panel():
    return {family: timer() for family in FAMILIES}


async def collect(host, factory, metrics):
    start = wall()
    rows = []
    for x in PREFIX:
        rows.append(await host.lesson(x, factory(x), approved=True))
    detect = wall()
    _, _, selected = infer(rows)
    metrics["teaching"].update(witness_selection_ns=wall()-detect)
    rows.append(await host.lesson(selected, factory(selected), approved=True))
    host.freeze()
    require(not set(SCORE).intersection(x for x, _ in rows), "disjoint features")
    metrics["teaching"].update(tasks=len(rows), calls=sum(1+int(y == 1) for _, y in rows),
                               wall_ns=wall()-start)
    metrics["teacher_native"].update(host.owner.meter)
    return rows


async def world(folder, worker, cell, binary, hidden, metrics, aggregate):
    mask, direction, family = hidden
    with opened(folder/"owner.sqlite", worker, cell, create=True) as owner, ExitStack() as stack:
        start = wall()
        host = Host(owner, binary, approved=True)
        metrics["setup"].update(host_ns=wall()-start)
        data = await collect(host, lambda x: market(mask, direction, family, x), metrics)
        start = wall()
        models = train(binary, data, metrics)
        metrics["setup"].update(train_ns=wall()-start)
        start = wall()
        predict = rules(folder, cell, data, metrics, host.stamp.source)
        metrics["setup"].update(rules_ns=wall()-start)
        require(digest(binary.read_bytes()) == host.code, "changed executable")
        bundles = {}
        for label in NATIVE:
            start = wall()
            bundle = pack(host.stamp, models[label])
            bundles[label] = bundle
            host.issue(label, bundle)
            metrics[label].update(pack_ns=wall()-start, weights=len(bundle.weights),
                                  manifests=len(bundle.manifest))
            check = lambda key=label, version=bundle: host.check(key, version)
            predict[label] = stack.enter_context(session(binary, bundle, check, metrics[label]))
            misses = sum(predict[label](x, key="support") != y for x, y in data)
            aggregate[family][label].update(support_miss=misses)
            if label == "protected":
                require(not misses, "required for deployment")
        for label in RULES:
            aggregate[family][label].update(support_miss=sum(predict[label](x) != y for x, y in data))

        for x in SCORE:
            # One additional, independently loaded process. Its prediction is checked
            # against the retained process before the latter's answer is consumed.
            protected = bundles["protected"]
            with session(binary, protected, lambda: host.check("protected", protected),
                         metrics["cold"]) as loaded:
                cold = loaded(x)
            offset = x % len(ARMS)
            for label in ARMS[offset:]+ARMS[:offset]:
                start = wall()
                host.check()
                proposed = predict[label](x)
                host.check()
                predicted = wall()
                if label == "protected":
                    require(cold == proposed, "warm and cold output")
                calls = await host.serve(x, proposed, token_hex(32),
                                         market(mask, direction, family, x), approved=True)
                end = wall()
                k = (x & mask).bit_count()
                aggregate[family][label].update(tasks=1, calls=calls, errors=calls-1,
                    completed=1, predict_ns=predicted-start, total_ns=end-start)
                aggregate[family][label].update({f"k{k}_n": 1, f"k{k}_errors": calls-1})
        metrics["setup"].update(worlds=1)


async def exercise(root, worker, cell, binary):
    require(version("openai-agents") == "0.28.0", "pinned SDK")
    metrics, aggregate = timer(), panel()
    for index, key in enumerate(product(MASKS, (False, True), FAMILIES)):
        path = root/str(index)
        path.mkdir(mode=0o700)
        await world(path, worker, cell, binary, key, metrics, aggregate)
    return dict(sdk=version("openai-agents"), binary_bytes=binary.stat().st_size,
                numpy=version("numpy"), costs=metrics, aggregate=aggregate)


def run(worker, cell, binary):
    begin = wall()
    with TemporaryDirectory() as tmp, offline():
        data = asyncio.run(exercise(Path(tmp), Path(worker), Path(cell), Path(binary)))
    return dict(elapsed_ns=wall()-begin, **data)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), indent=2, sort_keys=True))
