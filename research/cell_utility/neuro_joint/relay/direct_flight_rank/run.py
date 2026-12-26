from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check, encode
from ..direct_flight_delta.synthetic import bind
from ..direct_flight_delta.kernel import Native
from ..direct_flight_delta.codec import combine
from .audit import reference, verify, timing
from .workers import generate, launch
from .rank import TOTAL, OPTIONS

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py", "PLAN.md", "PROOF.md", "audit.py", "rank.py", "workers.py", "run.py",
         "test_rank.py", "../direct_flight_delta/synthetic.json", "../direct_flight_socket/protocol.py",
         "../direct_flight_stream/state.py", "../direct_flight_stream/wire.py",
         "../direct_flight_graph/wire.py", "../direct_flight_credit/replay.py")
RUNS = ("legacy", "ten_python", "ten_c", "ten_hia", "rank_python", "rank_c", "rank_hia")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(order, clock):
    source = lock()
    check(source == json.loads((HERE/"source.json").read_bytes()) and order in ("0", "1"), "source")
    t = tick()
    seeds, schedule = generate()
    state, amounts = reference(seeds, schedule)
    reverse = bool(int(order))
    old = json.loads((HERE/"../direct_flight_delta/synthetic.json").read_bytes())
    records = {}
    with TemporaryDirectory() as tmp:
        calls, image, build = bind(Path(tmp))
        check(image == old["source"], "equivalent machines")
        ops = {"python": combine, "c": Native(calls["c"]), "hia": Native(calls["hia"])}
        times = dict(reverse=int(reverse), build=build, units="ns [wall,cpu]", runs={})
        for variant in reversed(RUNS) if reverse else RUNS:
            mode, _, key = variant.partition("_")
            reports, clocks = launch(seeds, schedule, mode, reverse, ops.get(key))
            ledger = verify(reports, amounts[mode], state)
            check(mode not in records or records[mode] == ledger, "backend parity")
            records[mode] = ledger
            times["runs"][variant] = timing(reports, clocks)
    old_trace = old["simulated"]
    for mode, ref in (("legacy", ("old_up", "old_down")), ("ten", ("packed_up", "individual_down"))):
        check([records[mode][k] for k in ("up", "down")] == [old_trace[k] for k in ref], "same legacy")
    times["total"] = elapsed(t)
    Path(clock).write_bytes(encode(times)+bytes([10]))
    return dict(source=source, variants=list(RUNS), codebook=list(OPTIONS), ledger=records,
                short_masks=TOTAL[1]+TOTAL[2], barriers=576)


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
