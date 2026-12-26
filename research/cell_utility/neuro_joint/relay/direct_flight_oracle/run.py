from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_flight.run import elapsed, lock as flight_lock, tick
from ..direct_flight.simulator import World, check, digest, encode
from ..direct_flight_period.observed import Paired
from ..direct_flight_period.run import HERE as OLD, lock as period_lock
from ..direct_flight_stream.run import HERE as STREAM, lock as stream_lock
from .experiment import perform

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py", "PLAN.md", "PROOF.md", "run.py", "experiment.py", "graph.py", "test_oracle.py",
         "../direct_flight_period/source.json", "../direct_flight_period/selection.json",
         "../direct_flight_period/results.json")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(repo, order, clock_path):
    source = lock()
    check(source == json.loads((HERE/"source.json").read_bytes()) and order in ("0", "1"), "lock")
    t = tick()
    prior = json.loads((STREAM/"trajectory.json").read_bytes())
    selected = json.loads((OLD/"selection.json").read_bytes())
    scored = json.loads((OLD/"results.json").read_bytes())
    check(selected["source"] == scored["source"] == period_lock()
          and digest(selected) == scored["selection"] and prior["source"] == stream_lock()
          and flight_lock() == json.loads((HERE/"../direct_flight/source.json").read_bytes()), "sources")
    world = World(repo)
    check(prior["plan"] == digest([stream_lock(), world.metadata()]), "calendar")
    reverse = bool(int(order))
    times = dict(reverse=int(reverse), units="ns [wall,cpu]", load=elapsed(t))
    start = tick()
    src = Paired(world, prior, reverse, times.setdefault("harness", {}))
    times["verify"] = elapsed(start)
    experiment = perform(src, reverse, times, selected["observed"], scored["report"])
    physical = src.accounting()
    check(physical == scored["physical"], "same evaluator")
    times["total"] = elapsed(t)
    Path(clock_path).write_bytes(encode(times)+b"\n")
    return dict(source=source, experiment=experiment, physical=physical)


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
