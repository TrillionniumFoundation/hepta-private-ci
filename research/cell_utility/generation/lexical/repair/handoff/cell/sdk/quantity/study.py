"""Separate processes for parameter learning and offline mock service."""
import asyncio
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns as wall

from host.native_cell.exercise import offline
from .......data import require
from ..observation.study import Pipe
from ..cachebit.study import call
from ..outcome.protocol import N
from .learner import ARMS, fit
from .runner import episode

HERE = Path(__file__).resolve().parent


async def program(pipe, stage, timing):
    require(pipe.read(1) == b"T", "training only")
    t = wall()
    _, setup = await call(pipe, "setup")
    n, = pipe.read(1)
    require(n > 0, "eligible training tasks")
    timing["setup_ns"] = wall()-t
    start = wall()
    fees, examples = Counter(), []
    for _ in range(2*n):
        operations, row = await episode(pipe, "demo", None)
        fees.update(operations)
        examples.append(row)
    timing["demonstrations_ns"] = wall()-start
    start = wall()
    table = fit(examples)
    timing["fit_ns"] = wall()-start
    lock = dict(selected=n, setup=setup, demonstrations=fees, table=table, training=74,
                sent=pipe.sent, received=pipe.received,
                amounts={str(i): sum(y == i for _, _, y in examples) for i in (1, 2)})
    if stage == "train":
        pipe.send(b"E")
        return lock
    require(lock == json.loads((HERE/"lock.json").read_text()), "same approved local demonstrations")
    a, b = pipe.sent, pipe.received
    pipe.send(b"A")
    require(pipe.read(1) == b"R", "unchanged transfer panel")
    start = wall()
    screening, eligible = Counter(), 0
    for _ in range(N):
        x, costs = await call(pipe, "full")
        require(x in range(8), "same valid screening projection")
        eligible += x & 1
        screening.update(costs)
    require(pipe.read(1)[0] == eligible, "same eligible count")
    timing["screening_ns"] = wall()-start
    links = dict(sent=pipe.sent-a, received=pipe.received-b)
    total = {m: Counter() for m in ARMS}
    wire = {m: Counter() for m in ARMS}
    times = Counter()
    for _ in range(eligible*7):
        for method in ARMS:
            before, after = pipe.sent, pipe.received
            start = wall()
            costs, _ = await episode(pipe, method, table)
            times[method] += wall()-start
            total[method].update(costs)
            wire[method].update(sent=pipe.sent-before, received=pipe.received-after)
    timing["methods_ns"] = dict(times)
    return dict(screen=screening, screening_wire=links, sdk=total, wire=wire,
                sent=pipe.sent-a, received=pipe.received-b)


def study(repo, stage):
    require(stage in ("train", "test"), "phase")
    start, timing = wall(), {}
    with subprocess.Popen([sys.executable, "-B", "-m", __package__+".endpoint", str(repo)],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        pipe = Pipe(child)
        try:
            with offline():
                stats = asyncio.run(program(pipe, stage, timing))
        finally:
            child.stdin.close()
        raw = child.stdout.read()
        child.stdout.close()
        require(child.wait() == 0, "service closed")
    local = json.loads(raw)
    stats.update(local["report"])
    timing.update(local["clocks"], total_ns=wall()-start, summary_and_clock=len(raw))
    if stage == "test":
        for method, costs in stats["sdk"].items():
            require(sum(r[method]["entered"] for r in stats["scores"].values()) == costs["entered"],
                    "SDK and simulator agree")
    return stats, timing


if __name__ == "__main__":
    report, timing = study(Path(sys.argv[1]), sys.argv[2])
    print(json.dumps(report, sort_keys=True, indent=2))
    print(json.dumps(timing, sort_keys=True, indent=2), file=sys.stderr)
