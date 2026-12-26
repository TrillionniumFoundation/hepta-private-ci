from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import World, check, digest, encode
from ..direct_flight_bound.run import HERE as BOUND, lock as bound_lock, dependencies
from ..direct_flight_period.observed import Paired
from ..direct_flight_stream.run import HERE as STREAM
from ..direct_flight_exchange.run import lock as exchange_lock
from ..direct_flight_exchange.provider import Source, rotate
from .experiment import perform

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py", "PLAN.md", "PROOF.md", "run.py", "experiment.py", "solver.py", "persistent.py",
         "test_exact.py", "../direct_flight_bound/source.json", "../direct_flight_bound/results.json")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(repo, order, clock_path):
    source = lock()
    check(source == json.loads((HERE/"source.json").read_bytes()) and order in ("0", "1"), "lock")
    t = tick()
    dependencies()
    prior = json.loads((BOUND/"results.json").read_bytes())
    check(prior["source"] == bound_lock(), "older bounds")
    reverse = bool(int(order))
    times = dict(reverse=int(reverse), units="ns [wall,cpu]")
    out = dict(source=source)
    for rotate_roles, name in ((False, "original"), (True, "exchanged")):
        start = tick()
        world = World(repo)
        clocks = times.setdefault(name, {})
        harness = clocks.setdefault("harness", {})
        if rotate_roles:
            rotate(world)
            plan = digest([exchange_lock(), world.metadata()])
            src = Source(world, reverse, harness, True, plan)
        else:
            trajectory = json.loads((STREAM/"trajectory.json").read_bytes())
            src = Paired(world, trajectory, reverse, harness)
        clocks["load"] = elapsed(start)
        report = perform(src, prior[name]["comparison"], clocks, reverse)
        physical = src.accounting()
        check(physical == prior[name]["physical"], "same paired evaluator")
        out[name] = dict(physical=physical, comparison=report)
    times["total"] = elapsed(t)
    Path(clock_path).write_bytes(encode(times)+b"\n")
    return out


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
