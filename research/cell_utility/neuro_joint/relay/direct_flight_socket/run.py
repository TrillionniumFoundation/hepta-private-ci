from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_flight.run import elapsed, lock as base_lock, tick
from ..direct_flight.simulator import World, check, digest, encode
from ..direct_flight_stream.run import HERE as STREAM, lock as stream_lock
from .audit import timing, verify
from .interruption import fixtures
from .protocol import MODES
from .workers import launch

HERE = Path(__file__).resolve().parent
FILES = ("PLAN.md", "PROOF.md", "__init__.py", "audit.py", "interruption.py", "protocol.py",
         "workers.py", "run.py", "test_socket.py", "../direct_flight_stream/source.json",
         "../direct_flight_stream/trajectory.json", "../direct_flight_stream/results.json")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(repo, order, clock):
    source = lock()
    check(order in ("0", "1") and source == json.loads((HERE/"source.json").read_bytes()), "lock")
    old = json.loads((STREAM/"trajectory.json").read_bytes())
    check(old["source"] == stream_lock() and
          base_lock() == json.loads((STREAM/"../direct_flight/source.json").read_bytes()), "dependencies")
    start = tick()
    world = World(repo)
    times = dict(load=elapsed(start), units="ns [wall,cpu]", reverse=int(order), modes={})
    check(old["plan"] == digest([stream_lock(), world.metadata()]), "shared schedule")
    ledger = {}
    for mode in (MODES if order == "0" else reversed(MODES)):
        trial = bytes.fromhex(digest([old["plan"], mode, source]))
        records, clocks = launch(world, trial, old["online"]["state"], mode, int(order))
        ledger[mode] = verify(world, records, old["online"], mode)
        times["modes"][mode] = timing(records, clocks)
    check(len({v["reference"] for v in ledger.values()}) == 1, "matched execution")
    scores = json.loads((STREAM/"results.json").read_bytes())
    check(scores["trajectory"] == digest(old), "matched scores")
    outcome = scores["results"]["total"]["online"]
    check(all(v["scans"] == outcome["all_scans"] for v in ledger.values()), "selected work")
    times["total"] = elapsed(start)
    Path(clock).write_bytes(encode(times)+b"\n")
    return dict(source=source, trace=digest(old), modes=ledger, interruption=fixtures(),
                verified_cheap=outcome["cheap"], verified_feasible=outcome["feasible"])


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
