from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check, digest, encode
from ..direct_flight_bound.run import dependencies
from ..direct_flight_retry.run import HERE as RETRY, lock as retry_lock, provider
from ..direct_flight_purchase.run import HERE as PURCHASE, lock as purchase_lock
from ..direct_flight_witness.run import HERE as WITNESS, lock as witness_lock
from ..direct_flight_bucket.run import HERE as BUCKET, lock as bucket_lock
from ..direct_flight_rank.run import HERE as RANK, lock as rank_lock
from ..direct_flight_carry.run import HERE as CARRY, lock as carry_lock
from ..direct_flight_offer.run import HERE as OFFER, lock as offer_lock
from .experiment import perform, summarize
from ..direct_flight_closed.run import HERE as CLOSED, lock as closed_lock
from .build import build
from .adapter import verify
from .timing import HOST, NATIVE

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py", "PLAN.md", "batch.c", "batch.hia", "adapter.py", "build.py", "timing.py",
         "experiment.py", "run.py", "test_batch.py", "../direct_flight_closed/source.json",
         "../direct_flight_closed/results.json",
         "../direct_flight_offer/source.json", "../direct_flight_offer/results.json",
         "../direct_flight_carry/source.json", "../direct_flight_carry/results.json", "../direct_flight_witness/selection.json",
         "../direct_flight_witness/source.json", "../direct_flight_bucket/source.json",
         "../direct_flight_retry/selection.json", "../direct_flight_purchase/selection.json",
         "../direct_flight_visibility/experiment.py", "../direct_flight_visibility/view.py")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(repo, order, clock):
    t = tick()
    source = lock()
    check(order in ("0", "1") and json.loads((HERE/"source.json").read_bytes()) == source, "source")
    dependencies()
    check(bucket_lock() == json.loads((BUCKET/"source.json").read_bytes()), "bucket")
    check(rank_lock() == json.loads((RANK/"source.json").read_bytes()), "rank")
    base = json.loads((RETRY/"selection.json").read_bytes())
    purchase = json.loads((PURCHASE/"selection.json").read_bytes())
    witness = json.loads((WITNESS/"selection.json").read_bytes())
    check(base["source"] == retry_lock() and purchase["source"] == purchase_lock(), "base traces")
    check(witness["source"] == witness_lock(), "price trace")
    reverse = bool(int(order))
    carry = json.loads((CARRY/"results.json").read_bytes())
    check(carry["source"] == carry_lock() and carry["selection"] == digest(witness), "transport")
    offer = json.loads((OFFER/"results.json").read_bytes())
    check(offer["source"] == offer_lock() and offer["baseline"] == digest(carry), "attribution")
    closed = json.loads((CLOSED/"results.json").read_bytes())
    check(closed["source"] == closed_lock() and closed["baseline"] == digest(offer), "closed reference")
    results = dict(source=source, selection=digest(witness), baseline=digest(offer), closed=digest(closed))
    times = dict(reverse=int(reverse), units="ns [wall,cpu]")
    with TemporaryDirectory() as d:
        _, calls, results["artifacts"], times["build"] = build(Path(d))
    h = tick()
    results["abi_verified"] = verify(calls)
    times["verify"] = elapsed(h)
    times.update(host_repeats=HOST, driver_repeats=NATIVE)
    for name in ("original", "exchanged"):
        clocks = times.setdefault(name, {})
        src = provider(repo, name, reverse, False, clocks.setdefault("harness", {}))
        prior = witness[name]["observed"]
        observed = perform(src, reverse, clocks, base[name]["observed"], purchase[name]["observed"],
                           prior, offer[name]["observed"], calls, closed[name]["observed"])
        physical = src.accounting()
        physical["total_calls"] = physical["calls"]+observed["replay_calls"]
        physical["total_scans"] = physical["scans"]+observed["replay_scans"]
        check(all(v <= witness[name]["physical"][k] for k, v in physical.items()), "paid calls only")
        t1 = tick()
        panels = observed["panels"]
        results[name] = dict(observed=observed, physical=physical, original=summarize(panels[:1]),
                             reordered=summarize(panels[1:]))
        clocks["summary"] = elapsed(t1)
    times["total"] = elapsed(t)
    Path(clock).write_bytes(encode(times)+bytes([10]))
    return results


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
