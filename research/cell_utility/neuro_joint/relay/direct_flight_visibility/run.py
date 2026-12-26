from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check, digest, encode
from ..direct_flight_bound.run import dependencies
from ..direct_flight_retry.run import HERE as RETRY, lock as retry_lock, provider
from ..direct_flight_purchase.run import HERE as PURCHASE, lock as purchase_lock
from ..direct_flight_fare.run import HERE as FARE, lock as fare_lock
from .experiment import perform, summarize

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py", "PLAN.md", "PROOF.md", "run.py", "experiment.py", "view.py",
         "../direct_flight_fare/source.json", "../direct_flight_fare/selection.json",
         "test_view.py", "../direct_flight_purchase/source.json", "../direct_flight_purchase/selection.json",
         "../direct_flight_retry/source.json", "../direct_flight_retry/selection.json")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(repo, phase, order, clock_path):
    source = lock()
    check(source == json.loads((HERE/"source.json").read_bytes()) and
          phase in ("select", "score") and order in ("0", "1"), "lock")
    t = tick()
    dependencies()
    base = json.loads((RETRY/"selection.json").read_bytes())
    check(base["source"] == retry_lock(), "base")
    prices = json.loads((PURCHASE/"selection.json").read_bytes())
    check(prices["source"] == purchase_lock(), "prices")
    fare = json.loads((FARE/"selection.json").read_bytes())
    check(fare["source"] == fare_lock(), "historical prices")
    reverse, paired = bool(int(order)), phase == "score"
    times = dict(phase=phase, reverse=int(reverse), units="ns [wall,cpu]")
    out = dict(source=source)
    if paired:
        selected = json.loads((HERE/"selection.json").read_bytes())
        old = json.loads((FARE/"results.json").read_bytes())
        check(selected["source"] == source and old["source"] == fare_lock()
              and old["selection"] == digest(fare), "previous lock")
        out.update(selection=digest(selected), base_score=digest(old))
    for name in ("original", "exchanged"):
        clock = times.setdefault(name, {})
        start = tick()
        src = provider(repo, name, reverse, paired, clock.setdefault("harness", {}))
        clock["load"] = elapsed(start)
        observed, audit = perform(src, reverse, clock, base[name]["observed"], prices[name]["observed"],
                                  fare[name]["observed"],
                                  old[name]["report"] if paired else None)
        physical = src.accounting()
        physical["repeat_paid_calls"] = observed["replay_calls"]
        physical["repeat_paid_scans"] = observed["replay_scans"]
        physical["total_calls"] = physical["calls"]+physical["repeat_paid_calls"]
        physical["total_scans"] = physical["scans"]+physical["repeat_paid_scans"]
        if paired:
            check(selected[name]["observed"] == observed, "observed purchases")
            out[name] = dict(physical=physical, report=summarize(observed, audit))
        else:
            out[name] = dict(physical=physical, observed=observed)
    times["total"] = elapsed(t)
    Path(clock_path).write_bytes(encode(times)+b"\n")
    return out


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
