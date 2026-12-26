"""Frozen 74-example learner, transferred without selection to new device combinations."""
import asyncio
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns as wall

from host.native_cell.exercise import offline
from .......data import require
from ..cachebit.runner import observe, DONE
from ..cachebit.study import call
from ..observation.model import NTRAIN, MISSING, DETAILS, PERMUTATIONS
from ..observation.runner import observe as direct
from ..observation.study import Pipe
from ..quotient.codec import MAPS
from .roster import HERE, N
from .model import ARMS, DIRECT, PROJECT, Frozen


async def learn(pipe, timing):
    require(pipe.read(1) == b"T", "training ready")
    start = wall()
    _, setup = await call(pipe, "setup")
    require(pipe.read(1) == b"K", "tariff ready")
    training = []
    counts = Counter()
    for _ in range(NTRAIN):
        r, = pipe.read(1)
        x, cost = await call(pipe, "full")
        counts.update(cost)
        y, = pipe.read(1)
        training.append((r, x, y))
    timing["teaching_ns"] = wall()-start
    start = wall()
    model = Frozen(training)
    timing["fit_ns"] = wall()-start
    pipe.send(model.p.upload())
    for key in MAPS:
        raw = model.q.q.encoder[key]
        pipe.send(bytes([len(raw)])+raw)
    require(pipe.read(2) == bytes([setup["entered"], counts["entered"]]), "matching reads")
    summary = dict(receipts=model.digests, setup=setup, training=counts, labels=len(training),
                   sent=pipe.sent, received=pipe.received)
    return model, summary


async def project(pipe):
    symbols = []

    def read(op):
        value = pipe.one(op)
        if op == DETAILS:
            symbols.append(value)
        else:
            require(value == 0, "no identity input")
        return 0

    _, cost = await observe("full", "none", read)
    pipe.send(bytes([DONE, cost["entered"], cost["denied"]]))
    require(len(symbols) == 1, "one projected symbol")
    return symbols[0], cost


async def replay(pipe, model, timing):
    before, after = pipe.sent, pipe.received
    pipe.send(b"A")
    require(pipe.read(1) == b"R", "roster rechecked")
    fees = {k: Counter() for k in ARMS}
    links = {k: Counter() for k in ARMS}
    walltime = Counter()
    for _ in range(N):
        r, valid = pipe.read(2)
        for arm in ARMS:
            t = wall()
            a, b = pipe.sent, pipe.received
            if not valid:
                x, counts = MISSING, Counter(tasks=1, unsupported=1)
            elif arm in PROJECT:
                x, counts = await project(pipe)
            elif arm in DIRECT:
                x, counts = await direct(arm, True, pipe.one)
                pipe.send(bytes([DONE, counts["entered"], counts["denied"]]))
            else:
                q = model.p.local.query(r, arm) if arm == "C" else "none"
                x, counts = await call(pipe, arm, q)
            pair, fallback, bits = model.receive(arm, r, x)
            counts["reply_bits"] = bits
            counts["fallback"] += int(fallback)
            if valid and arm in PROJECT:
                pipe.send(bytes([pair[0]]))
                require(pipe.read(1) == b"K", "forecast committed")
                pipe.send(bytes([pair[1]]))
            else:
                pipe.send(bytes(pair))
            if arm == "C":
                pipe.send(model.p.local.control(r, x))
            fees[arm].update(counts)
            links[arm].update(sent=pipe.sent-a, received=pipe.received-b)
            walltime[arm] += wall()-t
    timing["test_ns"] = dict(walltime)
    return dict(operations=fees, links=links, sent=pipe.sent-before, received=pipe.received-after,
                shuffled_bytes=N*PERMUTATIONS)


async def program(pipe, stage, clocks):
    model, lock = await learn(pipe, clocks)
    if stage == "train":
        pipe.send(b"E")
        return lock
    require(lock == json.loads((HERE/"lock.json").read_text()), "frozen prior training")
    return await replay(pipe, model, clocks)


def study(repo, stage):
    started = wall()
    clocks = {}
    require(stage in ("train", "test"), "explicit stage")
    with subprocess.Popen([sys.executable, "-B", "-m", __package__+".endpoint", str(repo)],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        pipe = Pipe(child)
        try:
            with offline():
                report = asyncio.run(program(pipe, stage, clocks))
        finally:
            child.stdin.close()
        raw = child.stdout.read()
        child.stdout.close()
        require(child.wait() == 0, "simulator closed")
    result = json.loads(raw)
    report.update(result["summary"])
    clocks.update(result["clock"], total_ns=wall()-started, summary_and_clock=len(raw))
    if stage == "test":
        require(all(report["calls"].get(k, 0) == c["entered"] for k, c in report["operations"].items()),
                "matching independent calls")
    return report, clocks


if __name__ == "__main__":
    report, timing = study(Path(sys.argv[1]), sys.argv[2])
    print(json.dumps(report, sort_keys=True, indent=2))
    print(json.dumps(timing, sort_keys=True, indent=2), file=sys.stderr)
