from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_flight.run import elapsed, lock as base_lock, tick
from ..direct_flight.simulator import World, check, digest, encode
from ..direct_flight_stream.run import HERE as STREAM, lock as stream_lock
from ..direct_flight_audit.run import HERE as AUDIT, lock as audit_lock
from .cache import MODES
from .execute import simulate

HERE = Path(__file__).resolve().parent
FILES = ("PLAN.md", "PROOF.md", "__init__.py", "run.py", "cache.py", "execute.py", "test_cache.py",
         "../direct_flight_audit/source.json", "../direct_flight_audit/audit.json",
         "../direct_flight_stream/trajectory.json", "../direct_flight_stream/source.json",
         "../direct_flight/source.json")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(repo, order, clock):
    source = lock()
    check(source == json.loads((HERE/"source.json").read_bytes()) and order in ("0", "1"), "source")
    t = tick()
    old = json.loads((STREAM/"trajectory.json").read_bytes())
    prior = json.loads((AUDIT/"audit.json").read_bytes())
    check(old["source"] == stream_lock() and base_lock() == json.loads((HERE/"../direct_flight/source.json").read_bytes())
          and prior["source"] == audit_lock() and prior["trajectory"] == digest(old), "dependencies")
    world = World(repo)
    check(old["plan"] == digest([stream_lock(), world.metadata()]), "roster")
    reverse = bool(int(order))
    clocks = dict(load=elapsed(t), units="ns [wall,cpu]", reverse=int(reverse), modes={})
    results = {}
    for mode in reversed(MODES) if reverse else MODES:
        results[mode], clocks["modes"][mode] = simulate(world, old, prior["result"], mode, reverse)
    check(len({row["trace"] for row in results.values()}) == 1, "every decision and answer")
    shared = results["shared"]
    passed = (shared["calls"] < results["independent"]["calls"] and
              all(a["net_10000"] > 0 for a in shared["advantage"].values()))
    clocks["total"] = elapsed(t)
    Path(clock).write_bytes(encode(clocks)+b"\n")
    return dict(source=source, modes=results, matched=True, passed=passed)


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
