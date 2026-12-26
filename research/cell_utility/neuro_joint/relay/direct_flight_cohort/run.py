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
from ..direct_flight_evidence.run import HERE as EVIDENCE, lock as evidence_lock
from ..direct_flight_closed.run import HERE as CLOSED, lock as closed_lock
from ..direct_flight_stop.run import HERE as STOP, lock as stop_lock
from ..direct_flight_short.run import HERE as SHORT, lock as short_lock
from ..direct_flight_core.run import HERE as CORE, lock as core_lock
from ..direct_flight_grant.run import HERE as GRANT, lock as grant_lock
from ..direct_flight_float.run import HERE as FLOAT, lock as float_lock
from ..direct_flight_reserve.run import HERE as RESERVE, lock as reserve_lock
from ..direct_flight_admit.run import HERE as ADMIT, lock as admit_lock
from ..direct_flight_511.run import HERE as PREVIOUS, lock as prior_lock
from ..direct_flight_ipc.run import HERE as IPC, lock as ipc_lock
from ..direct_flight_meter.run import HERE as METER, lock as meter_lock
from ..direct_flight_join.run import HERE as JOIN, lock as join_lock
from .experiment import perform
from .build import build
from .kernel import verify,LOOPS

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py", "PLAN.md", "service.py", "workers.py", "verify.py", "build.py", "kernel.py",
         "meter.hia", "meter.c", "test_kernel.py", "test_service.py", "experiment.py", "run.py",
         "../direct_flight_meter/source.json", "../direct_flight_meter/results.json",
         "../direct_flight_join/source.json",
         "../direct_flight_ipc/results.json",
         "../direct_flight_ipc/source.json",
         "../direct_flight_511/results.json",
         "../direct_flight_511/source.json", "../direct_flight_socket/protocol.py",
         "../direct_flight_fused/channel.py", "../direct_flight_mux/code.py", "../direct_flight_delta/codec.py",
         "../direct_flight_stream/wire.py", "../direct_flight_graph/wire.py",
         "../direct_flight_admit/source.json", "../direct_flight_admit/results.json",
         "../direct_flight_reserve/source.json", "../direct_flight_reserve/results.json",
         "../direct_flight_float/source.json", "../direct_flight_float/results.json",
         "../direct_flight_grant/source.json", "../direct_flight_grant/results.json",
         "../direct_flight_short/source.json", "../direct_flight_short/results.json",
         "../direct_flight_core/source.json", "../direct_flight_core/results.json",
         "../direct_flight_stop/results.json", "../direct_flight_stop/source.json",
         "../direct_flight_evidence/source.json", "../direct_flight_evidence/results.json",
         "../direct_flight_closed/source.json",
         "../direct_flight_offer/source.json", "../direct_flight_offer/results.json", "../direct_flight_carry/source.json", "../direct_flight_carry/results.json", "../direct_flight_witness/selection.json",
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
    check(closed_lock() == json.loads((CLOSED/"source.json").read_bytes()), "closed formula")
    evidence = json.loads((EVIDENCE/"results.json").read_bytes())
    check(evidence["source"] == evidence_lock() and evidence["baseline"] == digest(offer), "observer")
    stop = json.loads((STOP/"results.json").read_bytes())
    check(stop["source"] == stop_lock() and stop["observer"] == digest(evidence), "stopped audits")
    short = json.loads((SHORT/"results.json").read_bytes())
    check(short["source"] == short_lock() and short["stopping"] == digest(stop), "fee table")
    core = json.loads((CORE/"results.json").read_bytes())
    check(core["source"] == core_lock(), "prior promises")
    grant = json.loads((GRANT/"results.json").read_bytes())
    check(grant["source"] == grant_lock() and grant["fees"] == digest(short), "prior grants")
    capital = json.loads((FLOAT/"results.json").read_bytes())
    check(capital["source"] == float_lock() and capital["grants"] == digest(grant), "prior ledger")
    previous = json.loads((RESERVE/"results.json").read_bytes())
    check(previous["source"] == reserve_lock() and previous["prior"] == digest(capital), "prior reserve")
    prior_fit = json.loads((ADMIT/"results.json").read_bytes())
    check(prior_fit["source"] == admit_lock() and prior_fit["previous"] == digest(previous), "admission")
    quota = json.loads((PREVIOUS/"results.json").read_bytes())
    check(quota["source"] == prior_lock() and quota["admission"] == digest(prior_fit), "prior quota")
    ipc = json.loads((IPC/"results.json").read_bytes())
    check(ipc["source"] == ipc_lock() and ipc["previous"] == digest(quota), "old socket workload")
    meter = json.loads((METER/"results.json").read_bytes())
    check(meter["source"] == meter_lock() and meter["previous"] == digest(quota), "meter")
    check(join_lock() == json.loads((JOIN/"source.json").read_bytes()), "joint stream")
    results = dict(source=source, previous=digest(ipc), meter=digest(meter))
    times = dict(reverse=int(reverse), units="ns [wall,cpu]")
    with TemporaryDirectory() as folder:
        _,calls,results["artifacts"],times["build"] = build(Path(folder))
        results["verified"] = verify(calls)
    times["loops"] = LOOPS
    for name in ("original", "exchanged"):
        clocks = times.setdefault(name, {})
        src = provider(repo, name, reverse, False, clocks.setdefault("harness", {}))
        prior = witness[name]["observed"]
        observed = perform(src, reverse, clocks, base[name]["observed"], purchase[name]["observed"],
                           prior, stop[name]["observed"], ipc[name]["observed"], meter[name]["observed"], calls)
        physical = src.accounting()
        physical["total_calls"] = physical["calls"]+observed["replay_calls"]
        physical["total_scans"] = physical["scans"]+observed["replay_scans"]
        check(all(v <= witness[name]["physical"][k] for k, v in physical.items()), "paid calls only")
        results[name] = dict(observed=observed, physical=physical)
    times["total"] = elapsed(t)
    Path(clock).write_bytes(encode(times)+bytes([10]))
    return results


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
