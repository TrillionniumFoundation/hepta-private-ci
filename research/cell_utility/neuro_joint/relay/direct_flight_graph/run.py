from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_flight.run import HERE as FLIGHT, elapsed, lock as reference_lock, tick
from ..direct_flight.simulator import World, check, digest, encode
from .collect import build
from .evaluate import evaluate

HERE = Path(__file__).resolve().parent
FILES = ("PLAN.md", "PROOF.md", "__init__.py", "graph.py", "wire.py", "collect.py",
         "evaluate.py", "run.py", "test_graph.py", "../direct_flight/source.json",
         "../direct_flight/training.json", "../direct_flight/results.json")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(repo, phase, order, clock_path):
    check(phase in ("train", "held") and order in ("0", "1"), "phase")
    start = tick()
    times = dict(phase=phase, order=int(order), units="ns [wall,cpu]")
    source = lock()
    prior = json.loads((FLIGHT/"training.json").read_bytes())
    check(source == json.loads((HERE/"source.json").read_bytes()) and
          prior["source"] == reference_lock(), "frozen sources")
    world = World(repo)
    times["startup"] = elapsed(start)
    aggregate, projected, tables = build(world, prior, source, int(order), times)
    training = dict(source=source, graph=aggregate)
    times["through_build"] = elapsed(start)
    if phase == "held":
        check(training == json.loads((HERE/"training.json").read_bytes()), "training freeze")
        original = json.loads((FLIGHT/"results.json").read_bytes())
        report = evaluate(world, prior, original, aggregate, projected, tables, int(order), times)
        output = dict(source=source, training=digest(training), report=report)
    else:
        output = training
    times["total"] = elapsed(start)
    Path(clock_path).write_bytes(encode(times)+b"\n")
    return output


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
