"""Same local execution process and scoped tariff across training and test."""
import asyncio
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns as wall

from host.native_cell.exercise import offline
from .......data import require
from ..observation.model import NTRAIN, NTEST, QUERIES, MISSING, symbols
from ..observation.study import Pipe
from .model import ARMS, Predictor, ENCODERS
from .runner import DONE, observe

HERE = Path(__file__).resolve().parent


async def call(pipe, arm, q="none"):
    if arm == "C":
        pipe.send(bytes([QUERIES.index(q)]))
    x, counts = await observe(arm, q, pipe.one)
    pipe.send(bytes([DONE, counts["entered"], counts["denied"]]))
    return x, counts


async def learn(pipe, clocks):
    require(pipe.read(1) == b"T", "training only")
    t = wall()
    _, setup = await call(pipe, "setup")
    require(pipe.read(1) == b"K", "cached public tariff")
    clocks["setup_ns"] = wall()-t
    count = Counter()
    train = []
    t = wall()
    for _ in range(NTRAIN):
        r, = pipe.read(1)
        x, used = await call(pipe, "full")
        count.update(used)
        y, = pipe.read(1)
        train.append((r, x, y))
    clocks["training_ns"] = wall()-t
    t = wall()
    model = Predictor(train)
    tables = model.upload()
    clocks["fit_ns"] = wall()-t
    pipe.send(tables)
    require(pipe.read(2) == bytes([setup["entered"], count["entered"]]), "training receipt")
    receipt = sha256(tables)
    for r in sorted(model.tables):
        for arm in ENCODERS:
            receipt.update(bytes(model.tables[r][arm].answers))
        receipt.update(bytes([QUERIES.index(model.local.selected[r])]))
        for arm in ("none", "C", "R", "full"):
            q = "UD" if arm == "full" else model.local.query(r, arm)
            receipt.update(bytes(model.forecast(r, arm, x) for x in symbols(q)))
    return model, dict(setup=setup, training=count, labels=len(train), unchanged=len(train)+1,
                       table_bytes=len(tables), fit=model.summary(), digest=receipt.hexdigest(),
                       sent=pipe.sent, received=pipe.received)


async def replay(pipe, model, clocks):
    start_sent, start_received = pipe.sent, pipe.received
    pipe.send(b"A")
    require(pipe.read(1) == b"R", "separate test inputs")
    stats = {k: Counter() for k in ARMS}
    timers = Counter()
    links = {k: Counter() for k in ARMS}
    for _ in range(NTEST):
        r, = pipe.read(1)
        for arm in ARMS:
            t = wall()
            a, b = pipe.sent, pipe.received
            selection = model.local.query(r, arm) if arm == "C" else "none"
            x, receipt = await call(pipe, arm, selection)
            estimate = model.forecast(r, arm, x)
            if x == MISSING:
                receipt["fallback"] += 1
            pipe.send(bytes([estimate]))
            require(pipe.read(1) == b"K", "prediction registered")
            timers[arm] += wall()-t
            links[arm].update(sent=pipe.sent-a, received=pipe.received-b)
            stats[arm].update(receipt)
    clocks["test_ns"] = dict(timers)
    return dict(operations=stats, wire=links, sent=pipe.sent-start_sent, received=pipe.received-start_received)


async def run(pipe, evaluate, clocks):
    student, training = await learn(pipe, clocks)
    if not evaluate:
        pipe.send(b"E")
        return training
    require(training == json.loads((HERE/"lock.json").read_text()), "training before activation")
    return await replay(pipe, student, clocks)


def study(repo, stage):
    require(stage in ("train", "test"), "explicit phase")
    clocks = {}
    start = wall()
    with subprocess.Popen([sys.executable, "-B", "-m", __package__+".endpoint", str(repo)],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as handle:
        pipe = Pipe(handle)
        try:
            with offline():
                report = asyncio.run(run(pipe, stage == "test", clocks))
        finally:
            handle.stdin.close()
        raw = handle.stdout.read()
        handle.stdout.close()
        require(handle.wait() == 0, "independent simulator closed")
    local = json.loads(raw)
    report.update(local["summary"])
    clocks.update(local["clock"])
    clocks.update(total_ns=wall()-start, summary_and_clocks_bytes=len(raw))
    if stage == "test":
        require(all(report["calls"][k] == v["entered"] for k, v in report["operations"].items()),
                "independent read totals")
    return report, clocks


if __name__ == "__main__":
    data, timers = study(Path(sys.argv[1]), sys.argv[2])
    print(json.dumps(data, sort_keys=True, indent=2))
    print(json.dumps(timers, sort_keys=True, indent=2), file=sys.stderr)
