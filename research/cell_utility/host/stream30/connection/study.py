"""Train/calibrate first. Public replay checks the frozen calibration before starting either child."""
import asyncio
from collections import Counter
from importlib.metadata import version
import json
from pathlib import Path
import sys
from resource import getrusage, RUSAGE_CHILDREN

from prefix import encoded
from stream_owner import require
from ..trial import offline
from .model import ARMS, allow, fit, begin, elapsed
from .worker import open_child
from .session import controls, episode, invoke
from .public import DIRECT

COLUMNS = ("n runners demand delivered pred hit waste stale early early_hit taken dropped scans fallback "
           "empty empty_hit decide issue clock see dispatch service output terminal lookup close "
           "audit audit_cpu wall host_cpu desk_cpu gate_cpu desk_bytes gate_bytes").split()


def get_time():
    x = getrusage(RUSAGE_CHILDREN)
    return round(1e9*(x.ru_utime+x.ru_stime))


def perf(worker):
    return worker.call("meter"), worker.rx+worker.tx


def diff(worker, prior):
    c, b = perf(worker)
    return c-prior[0], b-prior[1]


async def batch(desk, clock, stage, count, delay, name, model, selected, reverse):
    dp, cp = perf(desk), perf(clock)
    total = Counter()
    start = begin()
    order = range(count) if not reverse else reversed(range(count))
    for i in order:
        row = await episode(desk, clock, stage, i, i, delay, name, model, selected)
        total.update(row)
    total["wall"], total["host_cpu"] = elapsed(start)
    total["desk_cpu"], total["desk_bytes"] = diff(desk, dp)
    total["gate_cpu"], total["gate_bytes"] = diff(clock, cp)
    require(total["taken"] == total["hit"] and total["delivered"] == total["demand"]
            and total["scans"] == total["demand"] + total["waste"]
            and total["runners"] == count+total["demand"]
            and not total["fallback"] and not set(total)-set(COLUMNS), "invalid ledger")
    return [total[k] for k in COLUMNS]


async def replay(root, training):
    start = begin()
    initial = get_time()
    model, frozen, phases = fit(root, allow())
    require(encoded(frozen) == encoded(training["frozen"]), "calibration drift")
    chosen = frozen["selected"]
    phases["teaching"] = elapsed(start)
    results = {}
    with open_child("clock", root, phases) as (clock, metadata), open_child("desk", root, phases) as (desk, _):
        t = begin()
        await invoke(DIRECT, lambda: 0)
        phases["synthetic_warm"] = elapsed(t)
        for stage, count, _ in metadata:
            for delay in (2_000_000, 0):
                for reverse in (False, True):
                    name = f"{stage}_{delay//1000000}_{int(reverse)}"
                    results[name] = {}
                    for arm in (ARMS[::-1] if reverse else ARMS):
                        results[name][arm] = await batch(desk, clock, stage, count, delay, arm,
                                                         model, chosen, reverse)
        t = begin()
        checked = await controls(desk, clock, metadata, model, chosen)
        phases["control_host"] = elapsed(t)
        metadata = clock.call("inventory")
    phases["all"] = [*elapsed(start), get_time()-initial]
    return dict(columns=COLUMNS, results=results, phases=phases, controls=checked, inventory=metadata,
                sdk=version("openai-agents"), python=sys.version.split()[0])


def execute(mode, root):
    with offline():
        if mode == "train":
            t = begin()
            _, frozen, phases = fit(root, allow())
            doc = dict(frozen=frozen, phases=phases, total=elapsed(t))
        else:
            require(mode == "replay", "stage")
            locked = json.loads(Path(__file__).with_name("training.json").read_text())
            doc = asyncio.run(replay(root, locked))
        print(json.dumps(doc, separators=(",", ":")))


if __name__ == "__main__":
    execute(sys.argv[1], Path(sys.argv[2]))
