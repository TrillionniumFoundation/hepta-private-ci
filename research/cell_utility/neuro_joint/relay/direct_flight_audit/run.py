from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_flight.run import elapsed, lock as base_lock, tick
from ..direct_flight.simulator import World, check, digest, encode
from ..direct_flight_stream.run import HERE as STREAM, lock as stream_lock
from .audit import simulation

HERE = Path(__file__).resolve().parent
FILES = ("PLAN.md", "PROOF.md", "__init__.py", "audit.py", "bitset.py", "run.py", "verify.py",
         "test_audit.py", "../direct_flight/source.json", "../direct_flight_stream/source.json",
         "../direct_flight_stream/trajectory.json")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(repo, order, clock):
    source = lock()
    check(source == json.loads((HERE/"source.json").read_bytes()) and order in ("0", "1"), "source")
    t = tick()
    online = json.loads((STREAM/"trajectory.json").read_bytes())
    check(stream_lock() == online["source"] and
          base_lock() == json.loads((STREAM/"../direct_flight/source.json").read_bytes()), "pinned procedures")
    world = World(repo)
    check(online["plan"] == digest([stream_lock(), world.metadata()]), "catalog")
    times = dict(load=elapsed(t), reverse=int(order), units="ns [wall,cpu]")
    result = simulation(world, online, bool(int(order)), times)
    times["total"] = elapsed(t)
    Path(clock).write_bytes(encode(times)+b"\n")
    return dict(source=source, trajectory=digest(online), result=result)


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
