from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check, encode, digest
from ..direct_flight_delta.synthetic import bind
from ..direct_flight_delta.kernel import Native
from ..direct_flight_delta.codec import combine
from ..direct_flight_rank.audit import reference, verify, timing
from ..direct_flight_rank.workers import generate, launch as standalone
from ..direct_flight_rank.run import RUNS, HERE as RANK, lock as rank_lock
from .workers import launch
from .faults import prefixes, faults

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py", "PLAN.md", "PROOF.md", "workers.py", "channel.py", "run.py", "faults.py",
         "test_fused.py", "../direct_flight_rank/source.json", "../direct_flight_rank/results.json")
VARIANTS = [(k, paired) for k in RUNS for paired in (False, True)]


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def check_paired(records, expected, state):
    check(len(records) == 8 and all(r["states"] == state for r in records), "all installed")
    links = []
    for cell, (up, down) in enumerate(expected, 1):
        up -= 2*576
        down -= 2*575
        links.append([up, down])
        root, peer = records[0]["links"][cell], records[cell]["links"][0]
        check(root == [up, down, down+226, up+214, 579, 577], "root receipt amounts")
        check(peer == [up, down, up+214, down+226, 577, 579], "peer receipt amounts")
    a, b = [sum(v) for v in zip(*links, strict=True)]
    return dict(tables=state, up=a, down=b, total=a+b+3080, common=3080, links=links,
                confirmed=7*(579+577))


def run(order, clock):
    source = lock()
    check(source == json.loads((HERE/"source.json").read_bytes()) and order in ("0", "1"), "source")
    t = tick()
    previous = json.loads((RANK/"results.json").read_bytes())
    check(previous["source"] == rank_lock(), "prior")
    seeds, schedule = generate()
    state, amounts = reference(seeds, schedule)
    reverse = bool(int(order))
    old = json.loads((HERE/"../direct_flight_delta/synthetic.json").read_bytes())
    records = {}
    interrupted = faults()
    counts = prefixes()
    with TemporaryDirectory() as tmp:
        calls, image, startup = bind(Path(tmp))
        check(image == old["source"], "native programs")
        ops = {"python": combine, "c": Native(calls["c"]), "hia": Native(calls["hia"])}
        times = dict(reverse=int(reverse), build=startup, units="ns [wall,cpu]", runs={})
        for name, paired in reversed(VARIANTS) if reverse else VARIANTS:
            mode, _, key = name.partition("_")
            driver, audit = (launch, check_paired) if paired else (standalone, verify)
            reports, clocks = driver(seeds, schedule, mode, reverse, ops.get(key))
            ledger = audit(reports, amounts[mode], state)
            label = ("combined_" if paired else "explicit_")
            if paired:
                check(previous["ledger"][mode]["total"]-ledger["total"] == 16114, "guarantee")
            else:
                check(previous["ledger"][mode] == ledger, "base")
            check(label+mode not in records or records[label+mode] == ledger, "backends")
            records[label+mode] = ledger
            times["runs"][label+name] = timing(reports, clocks)
    times["total"] = elapsed(t)
    Path(clock).write_bytes(encode(times)+bytes([10]))
    return dict(source=source, previous=digest(previous), ledger=records, prefixes=counts,
                interrupted=interrupted, columns=["attempts", "accepted_incoming", "outgoing_confirmed",
                                                  "pending_outgoing", "stopped"])


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
