from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check, digest, encode
from ..direct_flight_bound.run import dependencies
from ..direct_flight_retry.run import HERE as RETRY, lock as retry_lock, provider
from ..direct_flight_purchase.run import HERE as PURCHASE, lock as purchase_lock
from ..direct_flight_witness.run import HERE as WITNESS, lock as witness_lock
from ..direct_flight_bucket.run import HERE as BUCKET, lock as bucket_lock
from ..direct_flight_rank.run import HERE as RANK, lock as rank_lock
from .experiment import perform, summarize

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py", "PLAN.md", "PROOF.md", "codec.py", "experiment.py", "run.py",
         "test_codec.py", "test_sync.py", "../direct_flight_witness/selection.json",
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
    results = dict(source=source, selection=digest(witness))
    times = dict(reverse=int(reverse), units="ns [wall,cpu]")
    for name in ("original", "exchanged"):
        clocks = times.setdefault(name, {})
        src = provider(repo, name, reverse, False, clocks.setdefault("harness", {}))
        prior = witness[name]["observed"]
        observed = perform(src, reverse, clocks, base[name]["observed"], purchase[name]["observed"], prior)
        physical = src.accounting()
        physical["total_calls"] = physical["calls"]+observed["replay_calls"]
        physical["total_scans"] = physical["scans"]+observed["replay_scans"]
        check(all(v <= witness[name]["physical"][k] for k, v in physical.items()), "paid calls only")
        results[name] = dict(observed=observed, physical=physical, score=summarize(observed, prior))
    times["total"] = elapsed(t)
    Path(clock).write_bytes(encode(times)+bytes([10]))
    return results


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
