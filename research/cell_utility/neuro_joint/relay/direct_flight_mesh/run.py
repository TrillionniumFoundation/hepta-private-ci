from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check, digest, encode
from ..direct_flight_bound.run import dependencies
from ..direct_flight_retry.run import HERE as RETRY, lock as retry_lock, provider
from ..direct_flight_purchase.run import HERE as PURCHASE, lock as purchase_lock
from ..direct_flight_visibility.run import HERE as FARE, lock as fare_lock
from ..direct_flight_witness.run import HERE as PRIOR, lock as prior_lock
from ..direct_flight_synergy.run import HERE as SYNERGY, lock as synergy_lock
from ..direct_flight_half.run import HERE as HALF, lock as half_lock
from ..direct_flight_hint.run import HERE as HIST,lock as history_lock
from ..direct_flight_hintcode.run import HERE as SHORT,lock as short_lock
from ..direct_flight_links.run import HERE as LOGICAL,lock as graph_lock
from ..direct_flight_phase.run import HERE as PHASE,lock as phase_lock
from ..direct_flight_carry.run import HERE as SUPPORT,lock as support_lock
from .experiment import perform

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py", "PLAN.md", "PROOF.md", "run.py", "experiment.py", "workers.py", "model.py",
         "audit.py", "test_mesh.py",
         "../direct_flight_links/results.json","../direct_flight_links/source.json",
         "../direct_flight_phase/results.json","../direct_flight_carry/results.json",
         "../direct_flight_carry/source.json","../direct_flight_ipc/workers.py",
         "../direct_flight_ipc/channel.py","../direct_flight_socket/protocol.py",
         "../direct_flight_fused/channel.py","../direct_flight_delta/codec.py",
         "../direct_flight_credit/replay.py","../direct_flight_stream/state.py",
         "../direct_flight_stream/wire.py","../direct_flight_graph/wire.py",
         "../direct_flight_mux/code.py",
         "../direct_flight_hint/results.json","../direct_flight_hint/source.json",
         "../direct_flight_hintcode/results.json","../direct_flight_hintcode/source.json",
         "../direct_flight_half/results.json", "../direct_flight_half/source.json",
         "../direct_flight_synergy/results.json", "../direct_flight_synergy/source.json",
         "../direct_flight_meter/codec.py", "../direct_flight_bucket/bucket.py",
         "../direct_flight_carry/codec.py", "../direct_flight_grant/grant.py",
         "../direct_flight_witness/selection.json", "../direct_flight_witness/source.json",
         "../direct_flight_evidence/evidence.py",
         "../direct_flight_visibility/source.json", "../direct_flight_visibility/selection.json",
         "../direct_flight_purchase/source.json", "../direct_flight_purchase/selection.json",
         "../direct_flight_retry/source.json", "../direct_flight_retry/selection.json")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def timing(clock):
    # Keep times only from this measurement, excluding repeated raw tool clock arrays.
    fields = ["pairs","fork","root","reports","join","wall","parent_cpu","child_cpu","total_cpu",
              "instrumentation"]
    result = {}
    for key,cases in clock["ipc"].items():
        rows = []
        for times in cases:
            stages = [0]+[times[f][0] for f in ("socketpairs","forked","closed","reported","complete")]
            row = [b-a for a,b in zip(stages,stages[1:])]
            row += list(times["complete"])+[times["child_cpu"],times["total_cpu"],sum(times["reports"])]
            check(sum(row[:5])==row[5] and sum(row[6:8])==row[8],"complete time")
            for k,pair in times["root"].items():
                names = [k+"_wall",k+"_cpu"]
                if k+"_wall" not in fields:
                    fields.extend(names)
                row += [pair[0],times["nodes_cpu"][k]]
            check(len(fields)==len(row),"times")
            rows.append(row)
        result[key] = rows
    return dict(fields=fields,rows=result,rollout=clock["rollout"])


def run(repo, order, clock_path):
    source = lock()
    check(source == json.loads((HERE/"source.json").read_bytes()) and
          order in ("0", "1"), "lock")
    t = tick()
    dependencies()
    base = json.loads((RETRY/"selection.json").read_bytes())
    check(base["source"] == retry_lock(), "base")
    prices = json.loads((PURCHASE/"selection.json").read_bytes())
    check(prices["source"] == purchase_lock(), "prices")
    fare = json.loads((FARE/"selection.json").read_bytes())
    check(fare["source"] == fare_lock(), "historical prices")
    witness = json.loads((PRIOR/"selection.json").read_bytes())
    check(witness["source"] == prior_lock(), "witness")
    synergy = json.loads((SYNERGY/"results.json").read_bytes())
    check(synergy["source"] == synergy_lock() and synergy["previous"]==digest(witness),"prior supports")
    previous = json.loads((HALF/"results.json").read_bytes())
    check(previous["source"]==half_lock() and previous["comparison"]==digest(synergy),"previous replay")
    archive = json.loads((HIST/"results.json").read_bytes())
    coded = json.loads((SHORT/"results.json").read_bytes())
    check(archive["source"]==history_lock() and coded["source"]==short_lock()
          and coded["hint"]==digest(archive),"prior service")
    archive2 = json.loads((LOGICAL/"results.json").read_bytes())
    phase = json.loads((PHASE/"results.json").read_bytes())
    carry = json.loads((SUPPORT/"results.json").read_bytes())
    check(archive2["source"]==graph_lock() and archive2["short"]==digest(coded),"logical")
    check(phase["source"]==phase_lock() and carry["source"]==support_lock(),"protocol")
    reverse = bool(int(order))
    times = dict(reverse=int(reverse), units="ns [wall,cpu]")
    out = dict(source=source, previous=digest(witness),logical=digest(archive2),carry=digest(carry),phase=digest(phase))
    for name in ("original","exchanged"):
        clock = times.setdefault(name,{})
        src = provider(repo,name,reverse,False,clock.setdefault("harness",{}))
        observed = perform(src,reverse,clock,base[name]["observed"],prices[name]["observed"],
                           witness[name]["observed"],synergy[name]["observed"],
                           archive2[name]["observed"],carry[name]["observed"])
        times[name] = timing(clock)
        physical = src.accounting()
        physical["total_calls"] = physical["calls"]+observed["replay_calls"]
        physical["total_scans"] = physical["scans"]+observed["replay_scans"]
        check(all(n <= witness[name]["physical"][k] for k,n in physical.items()),"paid calls")
        out[name] = dict(observed=observed,physical=physical)
    times["total"] = elapsed(t)
    Path(clock_path).write_bytes(encode(times)+b"\n")
    return out


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
