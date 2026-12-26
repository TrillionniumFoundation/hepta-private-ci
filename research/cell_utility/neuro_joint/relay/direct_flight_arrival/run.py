from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_flight.run import elapsed, lock as flight_lock, tick
from ..direct_flight.simulator import World, check, digest, encode
from ..direct_flight_period.observed import OnDemand, Paired
from ..direct_flight_period.run import HERE as OLD, lock as period_lock
from ..direct_flight_implicit.run import HERE as PREVIOUS, lock as implicit_lock
from ..direct_flight_midday.run import HERE as MIDDAY, lock as midday_lock
from ..direct_flight_stream.run import HERE as STREAM, lock as stream_lock
from .rollout import perform
from .compare import compare

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py", "PLAN.md", "PROOF.md", "run.py", "rollout.py", "compare.py", "test_arrival.py",
         "../direct_flight_period/source.json", "../direct_flight_implicit/source.json",
         "../direct_flight_midday/source.json")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(repo, phase, order, clock_path):
    source = lock()
    check(source == json.loads((HERE/"source.json").read_bytes()) and
          phase in ("select", "score") and order in ("0", "1"), "lock")
    t = tick()
    prior = json.loads((STREAM/"trajectory.json").read_bytes())
    check(period_lock() == json.loads((OLD/"source.json").read_bytes())
          and implicit_lock() == json.loads((PREVIOUS/"source.json").read_bytes())
          and midday_lock() == json.loads((MIDDAY/"source.json").read_bytes())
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
    observed, exact = perform(src, reverse, times, phase == "score")
    if phase == "select":
        out = dict(source=source, observed=observed)
    else:
        frozen = json.loads((HERE/"selection.json").read_bytes())
        previous = json.loads((PREVIOUS/"results.json").read_bytes())
        midday = json.loads((MIDDAY/"results.json").read_bytes())
        check(frozen["source"] == source and frozen["observed"] == observed
              and previous["source"] == implicit_lock() and midday["source"] == midday_lock(),
              "replayed choices")
        report = compare(observed, exact, previous["experiment"], midday["experiment"])
        out = dict(source=source, selection=digest(frozen), previous=digest(previous),
                   midday=digest(midday), experiment=report)
    out["physical"] = src.accounting()
    times["total"] = elapsed(t)
    Path(clock_path).write_bytes(encode(times)+b"\n")
    return out


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
