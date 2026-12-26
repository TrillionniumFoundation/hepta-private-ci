"""Rebuild the transfer learner; only afterwards request end-state trials."""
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
from ..transfer.study import learn
from .runner import execute
from .protocol import N, ARMS

HERE = Path(__file__).resolve().parent


async def program(pipe, test, timing):
    learner, training = await learn(pipe, timing)
    require(training == json.loads((HERE.parent/"transfer/lock.json").read_text()), "frozen old learner")
    training.update(training_amount=2, cache_includes_simulated_unit_price=True, amounts_in_training=38)
    if not test:
        pipe.send(b"E")
        return training
    require(training == json.loads((HERE/"lock.json").read_text()), "same local training record")
    sent, received = pipe.sent, pipe.received
    pipe.send(b"A")
    require(pipe.read(1) == b"R", "same roster")
    flows = {k: Counter() for k in ARMS}
    tally = {k: Counter() for k in ARMS}
    clocks = Counter()
    for _ in range(N):
        for k in ARMS:
            a, b = pipe.sent, pipe.received
            t = wall()
            costs = await execute(pipe, k, learner)
            clocks[k] += wall()-t
            tally[k].update(costs)
            flows[k].update(sent=pipe.sent-a, received=pipe.received-b)
    timing["branches_ns"] = dict(clocks)
    return dict(sdk=tally, wire=flows, sent=pipe.sent-sent, received=pipe.received-received)


def study(repo, stage):
    require(stage in ("train", "test"), "explicit phase")
    started = wall()
    timing = {}
    with subprocess.Popen([sys.executable, "-B", "-m", __package__+".endpoint", str(repo)],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        pipe = Pipe(child)
        try:
            with offline():
                report = asyncio.run(program(pipe, stage == "test", timing))
        finally:
            child.stdin.close()
        raw = child.stdout.read()
        child.stdout.close()
        require(child.wait() == 0, "local exercise finished")
    result = json.loads(raw)
    report.update(result["report"])
    timing.update(result["times"], total_ns=wall()-started, summary_and_clock=len(raw))
    if stage == "test":
        for k in ARMS:
            require(report["sdk"][k]["entered"] == report["totals"][k]["entered"], "same operation totals")
    return report, timing


if __name__ == "__main__":
    report, timing = study(Path(sys.argv[1]), sys.argv[2])
    print(json.dumps(report, sort_keys=True, indent=2))
    print(json.dumps(timing, sort_keys=True, indent=2), file=sys.stderr)
