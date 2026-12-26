from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_flight.run import elapsed, lock as flight_lock, tick
from ..direct_flight.simulator import World, check, digest, encode
from ..direct_flight_period.run import HERE as OLD, lock as period_lock
from ..direct_flight_implicit.run import HERE as PREVIOUS, lock as implicit_lock
from ..direct_flight_midday.run import HERE as MIDDAY, lock as midday_lock
from ..direct_flight_arrival.run import HERE as ARRIVAL, lock as arrival_lock
from ..direct_flight_stream.run import HERE as STREAM, lock as stream_lock
from .experiment import perform, compare
from .overlap import audit
from .provider import Source, rotate

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py", "PLAN.md", "PROOF.md", "run.py", "provider.py", "experiment.py", "overlap.py",
         "test_exchange.py", "../direct_flight_period/source.json", "../direct_flight_implicit/source.json",
         "../direct_flight_midday/source.json", "../direct_flight_arrival/source.json")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(repo, phase, order, clock_path):
    source = lock()
    check(source == json.loads((HERE/"source.json").read_bytes()) and
          phase in ("select", "score") and order in ("0", "1"), "lock")
    t = tick()
    for path, f in ((OLD, period_lock), (PREVIOUS, implicit_lock), (MIDDAY, midday_lock),
                    (ARRIVAL, arrival_lock), (STREAM, stream_lock), (HERE/"../direct_flight", flight_lock)):
        check(f() == json.loads((path/"source.json").read_bytes()), "sources")
    world = World(repo)
    prior = rotate(world)
    plan = digest([source, world.metadata()])
    reverse = bool(int(order))
    times = dict(reverse=int(reverse), phase=phase, units="ns [wall,cpu]", load=elapsed(t))
    start = tick()
    src = Source(world, reverse, times.setdefault("harness", {}), phase == "score", plan)
    times["open"] = elapsed(start)
    observed, exact = perform(src, reverse, phase == "score", times)
    if phase == "select":
        out = dict(source=source, observed=observed, plan=plan)
    else:
        frozen = json.loads((HERE/"selection.json").read_bytes())
        previous = json.loads((MIDDAY/"results.json").read_bytes())
        check(frozen["source"] == source and frozen["observed"] == observed and frozen["plan"] == plan
              and previous["source"] == midday_lock(), "replayed choices")
        report = compare(exact, previous["experiment"])
        start = tick()
        overlap = audit(src, prior, reverse, times.setdefault("extra_queries", {}))
        times["overlap"] = elapsed(start)
        out = dict(source=source, selection=digest(frozen), previous=digest(previous),
                   overlap=overlap, experiment=report)
    out["physical"] = src.accounting()
    times["total"] = elapsed(t)
    Path(clock_path).write_bytes(encode(times)+b"\n")
    return out


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
