from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_flight.run import elapsed, lock as flight_lock, tick
from ..direct_flight.simulator import World, check, digest, encode
from ..direct_flight_oracle.run import HERE as ORACLE, lock as oracle_lock
from ..direct_flight_period.observed import OnDemand, Paired
from ..direct_flight_period.run import HERE as OLD, lock as period_lock
from ..direct_flight_stream.run import HERE as STREAM, lock as stream_lock
from .evaluate import evaluate
from .selection import observe

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py", "PLAN.md", "PROOF.md", "run.py", "rule.py", "selection.py", "evaluate.py",
         "test_implicit.py", "../direct_flight_period/source.json", "../direct_flight_oracle/source.json")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(repo, phase, order, clock_path):
    source = lock()
    check(source == json.loads((HERE/"source.json").read_bytes())
          and phase in ("select", "score") and order in ("0", "1"), "lock")
    t = tick()
    prior = json.loads((STREAM/"trajectory.json").read_bytes())
    check(period_lock() == json.loads((OLD/"source.json").read_bytes())
          and prior["source"] == stream_lock()
          and flight_lock() == json.loads((HERE/"../direct_flight/source.json").read_bytes()), "sources")
    world = World(repo)
    check(prior["plan"] == digest([stream_lock(), world.metadata()]), "calendar")
    reverse = bool(int(order))
    times = dict(reverse=int(reverse), phase=phase, units="ns [wall,cpu]", load=elapsed(t))
    start = tick()
    factory = OnDemand if phase == "select" else Paired
    src = factory(world, prior, reverse, times.setdefault("harness", {}))
    times["open"] = elapsed(start)
    observed = observe(src, reverse, times)
    if phase == "select":
        out = dict(source=source, observed=observed)
    else:
        frozen = json.loads((HERE/"selection.json").read_bytes())
        previous = json.loads((OLD/"results.json").read_bytes())
        oracle = json.loads((ORACLE/"results.json").read_bytes())
        check(frozen["source"] == source and frozen["observed"] == observed,
              "replayed choices")
        check(oracle["source"] == oracle_lock() and previous["source"] == period_lock(),
              "verified dependency hashes")
        report = evaluate(src, observed, previous["report"], oracle["experiment"], reverse, times)
        out = dict(source=source, selection=digest(frozen), oracle=digest(oracle), experiment=report)
    out["physical"] = src.accounting()
    times["total"] = elapsed(t)
    Path(clock_path).write_bytes(encode(times)+b"\n")
    return out


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
