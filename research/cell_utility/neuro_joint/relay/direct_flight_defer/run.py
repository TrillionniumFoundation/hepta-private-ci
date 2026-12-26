from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check, digest, encode
from ..direct_flight_bound.run import dependencies
from ..direct_flight_retry.run import HERE as RETRY, lock as retry_lock, provider
from ..direct_flight_exact.run import HERE as EXACT, lock as exact_lock
from ..direct_flight_factor.run import HERE as ORD, lock as order_lock
from .experiment import perform, summarize

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py", "PLAN.md", "PROOF.md", "run.py", "rollout.py", "experiment.py", "test_defer.py", "rule.py",
         "synthetic.py", "synthetic.json", "../direct_flight_shared/source.json",
         "../direct_flight_factor/source.json", "../direct_flight_factor/selection.json",
         "../direct_flight_retry/source.json", "../direct_flight_retry/selection.json",
         "../direct_flight_exact/source.json")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(repo, phase, order, clock_path):
    source = lock()
    check(source == json.loads((HERE/"source.json").read_bytes()) and
          phase in ("select", "score") and order in ("0", "1"), "lock")
    t = tick()
    dependencies()
    prior = json.loads((ORD/"selection.json").read_bytes())
    check(prior["source"] == order_lock() and retry_lock() == json.loads((RETRY/"source.json").read_bytes()), "base")
    reverse, paired = bool(int(order)), phase == "score"
    times = dict(phase=phase, reverse=int(reverse), units="ns [wall,cpu]")
    out = dict(source=source)
    if paired:
        selected = json.loads((HERE/"selection.json").read_bytes())
        previous = json.loads((EXACT/"results.json").read_bytes())
        check(selected["source"] == source and previous["source"] == exact_lock(), "prior locks")
        out.update(selection=digest(selected), exact=digest(previous))
    for name in ("original", "exchanged"):
        clocks = times.setdefault(name, {})
        start = tick()
        src = provider(repo, name, reverse, paired, clocks.setdefault("harness", {}))
        clocks["load"] = elapsed(start)
        observed, scores = perform(src, reverse, prior[name]["observed"], clocks,
                                   previous[name]["comparison"]["profiles"] if paired else None)
        if paired:
            check(selected[name]["observed"] == observed, "same observations")
            report = summarize(observed["panels"], scores, observed["details"])
            out[name] = dict(physical=src.accounting(), report=report)
        else:
            out[name] = dict(physical=src.accounting(), observed=observed)
    times["total"] = elapsed(t)
    Path(clock_path).write_bytes(encode(times)+b"\n")
    return out


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
