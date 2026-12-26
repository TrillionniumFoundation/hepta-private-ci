from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_flight.run import elapsed, lock as flight_lock, tick
from ..direct_flight.simulator import World, check, digest, encode
from ..direct_flight_socket.run import HERE as SOCKET, lock as socket_lock
from ..direct_flight_stream.run import HERE as STREAM, lock as stream_lock
from .replay import ALL, audit_full, load, run_path
from .value import analyze

HERE = Path(__file__).resolve().parent
FILES = ("PLAN.md", "PROOF.md", "__init__.py", "run.py", "replay.py", "value.py", "test_credit.py",
         "../direct_flight/source.json", "../direct_flight_stream/source.json",
         "../direct_flight_socket/source.json", "../direct_flight_stream/results.json",
         "../direct_flight_socket/results.json", "../direct_flight_stream/trajectory.json")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(repo, order, clock):
    start = tick()
    source = lock()
    check(order in ("0", "1") and source == json.loads((HERE/"source.json").read_bytes()), "source")
    prior = json.loads((STREAM/"trajectory.json").read_bytes())
    observed = json.loads((STREAM/"results.json").read_bytes())
    socket = json.loads((SOCKET/"results.json").read_bytes())
    check(prior["source"] == stream_lock() and digest(prior) == observed["trajectory"]
          and socket["source"] == socket_lock()
          and flight_lock() == json.loads((HERE/"../direct_flight/source.json").read_bytes()), "pins")
    world = World(repo)
    check(digest([stream_lock(), world.metadata()]) == prior["plan"], "calendar")
    reverse = bool(int(order))
    times = dict(reverse=int(reverse), units="ns [wall,cpu]", load=elapsed(start))
    rows, initial, setup = load(world, prior, reverse, times)
    t = tick()
    full = run_path(rows, initial, setup["setup"], ALL, reverse)
    audit_full(rows, initial, full, prior, socket)
    private = run_path(rows, initial, setup["setup"], 0, reverse, private=True)
    times["full_audit_and_private"] = elapsed(t)
    indices = range(255, -1, -1) if reverse else range(256)
    true, invalid = [None]*256, [None]*256
    t = tick()
    for key in indices:
        true[key] = run_path(rows, initial, setup["setup"], key, reverse)
    check(true[ALL] == full, "all contributors")
    times["actual"] = elapsed(t)
    for item, name in ((true[0], "frozen"), (full, "online")):
        baseline = observed["results"]["total"][name]
        check(item["cheap"] == baseline["cheap"] and item["feasible"] == baseline["feasible"]
              and item["scans"] == baseline["all_scans"] and item["calls"] == baseline["all_calls"],
              "prior policy totals")
    t = tick()
    for key in indices:
        invalid[key] = run_path(rows, initial, setup["setup"], key, reverse, replay=full["selected"])
    check(invalid[0] == true[0] and invalid[ALL] == full, "endpoint controls")
    times["invalid"] = elapsed(t)
    t = tick()
    result = analyze(true, invalid, private)
    times["analysis"] = elapsed(t)
    times["total"] = elapsed(start)
    Path(clock).write_bytes(encode(times)+b"\n")
    return dict(source=source, evaluator=setup, analysis=result)


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
