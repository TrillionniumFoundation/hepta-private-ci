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
from ..direct_flight_links.run import HERE as HIST,lock as history_lock,RETAIN
from ..direct_flight_hintcode.run import HERE as SHORT,lock as short_lock
from .experiment import perform

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py", "PLAN.md", "PROOF.md", "run.py", "experiment.py", "../direct_flight_links/graph.py", "relay.py", "opt.py",
         "../direct_flight_links/results.json","../direct_flight_links/source.json",
         "../direct_flight_hintcode/results.json","../direct_flight_hintcode/source.json",
         "../direct_flight_half/results.json", "../direct_flight_half/source.json",
         "../direct_flight_synergy/results.json", "../direct_flight_synergy/source.json",
         "../direct_flight_meter/codec.py", "../direct_flight_bucket/bucket.py",
         "../direct_flight_carry/codec.py", "../direct_flight_grant/grant.py",
         "../direct_flight_witness/selection.json", "../direct_flight_witness/source.json",
         "../direct_flight_evidence/evidence.py",
         "../direct_flight_visibility/source.json", "../direct_flight_visibility/selection.json",
         "test_deletion.py", "../direct_flight_purchase/source.json", "../direct_flight_purchase/selection.json",
         "../direct_flight_retry/source.json", "../direct_flight_retry/selection.json")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


FIELDS = ("copies","answered","required","optional","scans","open",
          "old_up","old_down","old_prices_up","old_prices_down",
          "min_up","min_down","min_prices_up","min_prices_down",
          "best","extra","lower")


def compact(current,older):
    rows = []
    for now,prior in zip(current["panels"],older["rows"],strict=True):
        values = {}
        indices = [older["policies"].index(k) for k in current["rules"]]
        check([[e[i] for i in indices] for e in prior["events"]]==
              [r[2] for r in now["observed"] if r],"same rights")
        for key,data in now["methods"].items():
            counts = dict(zip(current["fields"],data["counts"],strict=True))
            values[key] = [counts[k] for k in RETAIN]+data.get("graph",[0]*10)
            check(values[key]==prior["values"][key],"previous transmission and decisions")
        report = now["methods"]["all"]
        rows.append([*report["trim"],report["maximum"]])
    return dict(fields=list(FIELDS)+["peak_optional"],rows=rows,receipt=digest(current))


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
          and archive["short"]==digest(coded),"prior service")
    reverse = bool(int(order))
    times = dict(reverse=int(reverse), units="ns [wall,cpu]")
    out = dict(source=source, previous=digest(witness),comparison=digest(synergy),half=digest(previous),study=digest(archive))
    for name in ("original","exchanged"):
        clock = times.setdefault(name,{})
        src = provider(repo,name,reverse,False,clock.setdefault("harness",{}))
        observed = perform(src,reverse,clock,base[name]["observed"],prices[name]["observed"],
                           witness[name]["observed"],synergy[name]["observed"])
        old = previous[name]["observed"]
        check(observed["fields"][:len(old["fields"])]==old["fields"],"common fields")
        for a,b in zip(observed["panels"],old["panels"],strict=True):
            earlier,now = b["methods"]["gate"],a["methods"]["gate"]
            check(earlier["counts"] == now["counts"][:len(old["fields"])] and
                  earlier["rewards"]==now["rewards"],"gate controls, prices and award")
            for u,v in zip(a["observed"],b["observed"],strict=True):
                check(u is None and v is None or (u and v and u[:2]==v[:2] and u[2][0]==v[2][0]),"gate receipts")
        physical = src.accounting()
        physical["total_calls"] = physical["calls"]+observed["replay_calls"]
        physical["total_scans"] = physical["scans"]+observed["replay_scans"]
        check(all(n <= witness[name]["physical"][k] for k,n in physical.items()),"paid calls")
        out[name] = dict(observed=compact(observed,archive[name]["observed"]),physical=physical)
    times["total"] = elapsed(t)
    Path(clock_path).write_bytes(encode(times)+b"\n")
    return out


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
