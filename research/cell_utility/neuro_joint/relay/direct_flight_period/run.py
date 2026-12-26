from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_flight.run import elapsed, lock as flight_lock, tick
from ..direct_flight.simulator import World, check, digest, encode
from ..direct_flight_delay.run import HERE as DELAY
from ..direct_flight_stream.run import HERE as STREAM, lock as stream_lock
from .compare import score_paths
from .experiment import perform
from .observed import OnDemand, Paired

HERE = Path(__file__).resolve().parent
FILES = ("PLAN.md", "PROOF.md", "__init__.py", "run.py", "observed.py", "experiment.py", "compare.py",
         "policy.py", "rollout.py", "test_period.py", "../direct_flight/source.json",
         "../direct_flight_stream/source.json", "../direct_flight_stream/trajectory.json",
         "../direct_flight_credit/replay.py", "../direct_flight_delay/route.py",
         "../direct_flight_delay/source.json")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(repo, phase, order, clock_path):
    source = lock()
    check(source == json.loads((HERE/"source.json").read_bytes()) and
          phase in ("select", "score") and order in ("0", "1"), "lock")
    t = tick()
    prior = json.loads((STREAM/"trajectory.json").read_bytes())
    check(prior["source"] == stream_lock() and
          flight_lock() == json.loads((HERE/"../direct_flight/source.json").read_bytes()), "dependencies")
    world = World(repo)
    check(prior["plan"] == digest([stream_lock(), world.metadata()]), "calendar")
    reverse = bool(int(order))
    times = dict(phase=phase, reverse=int(reverse), units="ns [wall,cpu]", load=elapsed(t))
    if phase == "select":
        reader = OnDemand(world, prior, reverse, times.setdefault("harness", {}))
        observed, _ = perform(reader, reverse, times)
        output = dict(source=source, observed=observed, physical=reader.accounting())
    else:
        frozen = json.loads((HERE/"selection.json").read_bytes())
        check(frozen["source"] == source, "selection lock")
        reader = Paired(world, prior, reverse, times.setdefault("harness", {}))
        observed, exact = perform(reader, reverse, times, paired=True)
        check(observed == frozen["observed"], "independent trajectories")
        old = json.loads((DELAY/"results.json").read_bytes())
        check(old["source"] == json.loads((DELAY/"source.json").read_bytes()), "fixed controls")
        report = score_paths(observed, exact, old["experiment"])
        output = dict(source=source, selection=digest(frozen), controls=digest(old),
                      physical=reader.accounting(), report=report)
    times["total"] = elapsed(t)
    Path(clock_path).write_bytes(encode(times)+b"\n")
    return output


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
