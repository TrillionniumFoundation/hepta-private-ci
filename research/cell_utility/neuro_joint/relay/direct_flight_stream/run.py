from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_flight.run import elapsed, lock as flight_lock, tick
from ..direct_flight.simulator import World, check, digest, encode
from .evaluate import compare, execute
from .online import forward

HERE = Path(__file__).resolve().parent
FILES = ("PLAN.md", "PROOF.md", "__init__.py", "state.py", "wire.py", "online.py", "evaluate.py",
         "run.py", "test_stream.py", "../direct_flight/source.json", "../direct_flight_graph/wire.py")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(repo, phase, order, clock):
    check(phase in ("online", "paired") and order in ("0", "1"), "phase")
    source = lock()
    check(source == json.loads((HERE/"source.json").read_bytes()) and
          flight_lock() == json.loads((HERE/"../direct_flight/source.json").read_bytes()), "source")
    start = tick()
    clocks = dict(phase=phase, reverse=int(order), units="ns [wall,cpu]", online={})
    world = World(repo)
    plan = digest([source, world.metadata()])
    clocks["load"] = elapsed(start)
    path, table, trace = forward(world, plan, int(order), clocks["online"])
    output = dict(source=source, plan=plan, online=path)
    if phase == "paired":
        check(output == json.loads((HERE/"trajectory.json").read_bytes()), "causal trajectory lock")
        results, groups = execute(world, path, table, trace, plan, int(order), clocks.setdefault("paired", {}))
        t = tick()
        comparison = compare(results["total"], groups)
        clocks["statistics"] = elapsed(t)
        output = dict(source=source, trajectory=digest(output), results=results, comparison=comparison)
    clocks["total"] = elapsed(start)
    Path(clock).write_bytes(encode(clocks)+b"\n")
    return output


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
