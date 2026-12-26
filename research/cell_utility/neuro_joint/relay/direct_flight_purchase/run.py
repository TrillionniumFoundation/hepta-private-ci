from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check, digest, encode
from ..direct_flight_bound.run import dependencies
from ..direct_flight_retry.run import HERE as RETRY, lock as retry_lock, provider
from .experiment import perform, summarize

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py", "PLAN.md", "PROOF.md", "run.py", "buy.py", "experiment.py", "test_purchase.py",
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
    reverse, paired = bool(int(order)), phase == "score"
    times = dict(phase=phase, reverse=int(reverse), units="ns [wall,cpu]")
    out = dict(source=source)
    if paired:
        selected = json.loads((HERE/"selection.json").read_bytes())
        old = json.loads((RETRY/"results.json").read_bytes())
        check(selected["source"] == source and old["source"] == retry_lock()
              and old["selection"] == digest(base), "previous lock")
        out.update(selection=digest(selected), base_score=digest(old))
    for name in ("original", "exchanged"):
        clock = times.setdefault(name, {})
        start = tick()
        src = provider(repo, name, reverse, paired, clock.setdefault("harness", {}))
        clock["load"] = elapsed(start)
        observed, audit = perform(src, reverse, clock, base[name]["observed"],
                                  old[name]["report"] if paired else None)
        if paired:
            check(selected[name]["observed"] == observed, "observed purchases")
            out[name] = dict(physical=src.accounting(), report=summarize(observed, audit))
        else:
            out[name] = dict(physical=src.accounting(), observed=observed)
    times["total"] = elapsed(t)
    Path(clock_path).write_bytes(encode(times)+b"\n")
    return out


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
