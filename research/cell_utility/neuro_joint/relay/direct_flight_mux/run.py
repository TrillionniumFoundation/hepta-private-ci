from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check, encode, digest
from ..direct_flight_delta.synthetic import bind
from ..direct_flight_delta.kernel import Native
from ..direct_flight_delta.codec import combine
from ..direct_flight_rank.audit import timing
from ..direct_flight_rank.workers import generate
from ..direct_flight_rank.run import lock as rank_lock, HERE as RANK
from ..direct_flight_fused.run import lock as fused_lock, HERE as FUSED, check_paired
from .workers import launch
from .code import PROFILES
from .verify import stale, coverage, reference

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py", "PLAN.md", "PROOF.md", "channel.py", "code.py", "verify.py", "workers.py",
         "run.py", "test_mux.py", "../direct_flight_fused/source.json", "../direct_flight_fused/results.json")
RUNS = [(mode, op) for op in ("python", "c", "hia") for mode in ("rank", *PROFILES)]


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(order, clock):
    t = tick()
    source = lock()
    check(source == json.loads((HERE/"source.json").read_bytes()) and order in ("0", "1"), "source")
    previous = json.loads((FUSED/"results.json").read_bytes())
    check(previous["source"] == fused_lock() and json.loads((RANK/"source.json").read_bytes()) == rank_lock(),
          "earlier experiments")
    reverse = bool(int(order))
    old = json.loads((HERE/"../direct_flight_delta/synthetic.json").read_bytes())
    seeds, schedule = generate()
    control = previous["ledger"]["combined_rank"]
    lengths = reference(seeds, schedule)
    records, checks = {}, {}
    for n in (144, 576):
        checks[str(n)] = {k: dict(headers=coverage(n, k), stale=stale(n, k)) for k in PROFILES}
    with TemporaryDirectory() as tmp:
        calls, image, build = bind(Path(tmp))
        check(image == old["source"], "native binaries")
        ops = {"python": combine, "hia": Native(calls["hia"]), "c": Native(calls["c"])}
        times = dict(reverse=int(reverse), build=build, units="ns [wall,cpu]", runs={})
        for mode, op in reversed(RUNS) if reverse else RUNS:
            reports, stats = launch(seeds, schedule, mode, reverse, ops[op])
            ledger = check_paired(reports, lengths[mode], control["tables"])
            check(mode not in records or records[mode] == ledger, "native equivalence")
            if mode == "rank":
                check(ledger == control, "same baseline")
            records[mode] = ledger
            times["runs"][mode+"_"+op] = timing(reports, stats)
    times["total"] = elapsed(t)
    Path(clock).write_bytes(encode(times)+bytes([10]))
    return dict(source=source, prior=digest(previous), checks=checks, ledger=records)


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
