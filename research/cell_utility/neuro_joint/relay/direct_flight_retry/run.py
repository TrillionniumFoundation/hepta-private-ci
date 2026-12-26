from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import World, check, digest, encode
from ..direct_flight_bound.run import dependencies, lock as bound_lock, HERE as BOUND
from ..direct_flight_exact.run import HERE as EXACT, lock as exact_lock
from ..direct_flight_period.observed import Paired, OnDemand
from ..direct_flight_stream.run import HERE as STREAM
from ..direct_flight_exchange.run import HERE as EXCHANGE, lock as exchange_lock
from ..direct_flight_exchange.provider import Source, rotate
from ..direct_flight_midday.run import HERE as MIDDAY
from .experiment import perform
from .policy import PERIODS

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py", "PLAN.md", "PROOF.md", "run.py", "policy.py", "experiment.py", "test_retry.py",
         "../direct_flight_bound/source.json", "../direct_flight_exact/source.json")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def earlier(name):
    prior = EXACT/"results.json"
    exact = json.loads(prior.read_bytes())
    check(exact["source"] == exact_lock(), "exact lock")
    front = exact[name]["comparison"]["profiles"][0]
    check(front["lower"] == front["upper"] and not front["truncated"], "prior certificate")
    anchors = {}
    if name == "original":
        past = json.loads((MIDDAY/"results.json").read_bytes())["experiment"]
        for k in PERIODS:
            anchors[k] = [dict(zip(past["fields"], p["policies"][f"k{k}_{k}"], strict=True))
                          for p in past["rows"]]
    else:
        observed = json.loads((EXCHANGE/"selection.json").read_bytes())["observed"]
        report = json.loads((EXCHANGE/"results.json").read_bytes())["experiment"]
        for k in PERIODS:
            anchors[k] = [dict(cheap=r[f"k{k}"][0], wire=o["policies"][f"k{k}"][2])
                          for o, r in zip(observed["panels"], report["rows"], strict=True)]
    return anchors, front["upper"]


def provider(repo, name, reverse, paired, harness):
    world = World(repo)
    if name == "exchanged":
        rotate(world)
        plan = digest([exchange_lock(), world.metadata()])
        return Source(world, reverse, harness, paired, plan)
    prior = json.loads((STREAM/"trajectory.json").read_bytes())
    return (Paired if paired else OnDemand)(world, prior, reverse, harness)


def run(repo, phase, order, clock_path):
    source = lock()
    check(source == json.loads((HERE/"source.json").read_bytes()) and order in ("0", "1")
          and phase in ("select", "score"), "lock")
    t = tick()
    dependencies()
    check(bound_lock() == json.loads((BOUND/"source.json").read_bytes()), "bound")
    reverse, paired = bool(int(order)), phase == "score"
    times = dict(phase=phase, reverse=int(reverse), units="ns [wall,cpu]")
    out = dict(source=source)
    if paired:
        frozen = json.loads((HERE/"selection.json").read_bytes())
        check(frozen["source"] == source, "selection lock")
        out["selection"] = digest(frozen)
    for name in ("original", "exchanged"):
        clocks = times.setdefault(name, {})
        start = tick()
        src = provider(repo, name, reverse, paired, clocks.setdefault("harness", {}))
        clocks["load"] = elapsed(start)
        observed, report = perform(src, reverse, clocks, *(earlier(name) if paired else ()))
        if paired:
            check(frozen[name]["observed"] == observed, "observed path")
            out[name] = dict(physical=src.accounting(), report=report)
        else:
            out[name] = dict(physical=src.accounting(), observed=observed)
    times["total"] = elapsed(t)
    Path(clock_path).write_bytes(encode(times)+b"\n")
    return out


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
