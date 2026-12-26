from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import World, check, digest, encode
from ..direct_flight_period.observed import Paired
from ..direct_flight_stream.run import HERE as STREAM
from ..direct_flight_arrival.run import HERE as ARRIVAL
from ..direct_flight_exchange.run import HERE as EXCHANGE, lock as exchange_lock
from ..direct_flight_exchange.repair import lock as repair_lock
from ..direct_flight_exchange.provider import Source, rotate
from .experiment import perform

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py", "PLAN.md", "PROOF.md", "run.py", "experiment.py", "interval.py", "test_bound.py",
         "../direct_flight_stream/trajectory.json", "../direct_flight_arrival/results.json",
         "../direct_flight_exchange/results.json", "../direct_flight_exchange/repair_lock.json")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def dependencies():
    from ..direct_flight.run import HERE as FLIGHT, lock as flight_lock
    from ..direct_flight_stream.run import lock as stream_lock
    from ..direct_flight_period.run import HERE as PERIOD, lock as period_lock
    from ..direct_flight_implicit.run import HERE as IMPLICIT, lock as implicit_lock
    from ..direct_flight_midday.run import HERE as MIDDAY, lock as midday_lock
    from ..direct_flight_arrival.run import lock as arrival_lock
    for folder, f in ((FLIGHT, flight_lock), (STREAM, stream_lock), (PERIOD, period_lock),
                      (IMPLICIT, implicit_lock), (MIDDAY, midday_lock), (ARRIVAL, arrival_lock),
                      (EXCHANGE, exchange_lock)):
        check(f() == json.loads((folder/"source.json").read_bytes()), "dependency lock")
    check(repair_lock() == json.loads((EXCHANGE/"repair_lock.json").read_bytes()), "repair")


def run(repo, order, clock_path):
    source = lock()
    check(source == json.loads((HERE/"source.json").read_bytes()) and order in ("0", "1"), "lock")
    t = tick()
    dependencies()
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
            old = json.loads((EXCHANGE/"results.json").read_bytes())
            check(src.setup == json.loads((EXCHANGE/"selection.json").read_bytes())["observed"]["setup"],
                  "rotated setup")
        else:
            trajectory = json.loads((STREAM/"trajectory.json").read_bytes())
            src = Paired(world, trajectory, reverse, harness)
            old = json.loads((ARRIVAL/"results.json").read_bytes())
        clocks["load"] = elapsed(start)
        report = perform(src, old["experiment"], rotate_roles, clocks)
        physical = src.accounting()
        check(physical == old["physical"], "paired simulation")
        out[name] = dict(physical=physical, comparison=report)
    times["total"] = elapsed(t)
    Path(clock_path).write_bytes(encode(times)+b"\n")
    return out


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
