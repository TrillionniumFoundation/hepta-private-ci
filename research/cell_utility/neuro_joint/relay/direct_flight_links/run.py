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
from .experiment import perform

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py", "PLAN.md", "PROOF.md", "run.py", "experiment.py", "graph.py", "relay.py",
         "../direct_flight_hint/results.json","../direct_flight_hint/source.json",
         "../direct_flight_hintcode/results.json","../direct_flight_hintcode/source.json",
         "../direct_flight_half/results.json", "../direct_flight_half/source.json",
         "../direct_flight_synergy/results.json", "../direct_flight_synergy/source.json",
         "../direct_flight_meter/codec.py", "../direct_flight_bucket/bucket.py",
         "../direct_flight_carry/codec.py", "../direct_flight_grant/grant.py",
         "../direct_flight_witness/selection.json", "../direct_flight_witness/source.json",
         "../direct_flight_evidence/evidence.py",
         "../direct_flight_visibility/source.json", "../direct_flight_visibility/selection.json",
         "test_graph.py", "../direct_flight_purchase/source.json", "../direct_flight_purchase/selection.json",
         "../direct_flight_retry/source.json", "../direct_flight_retry/selection.json")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


RETAIN = ("hit","two","sent","answers","complete_up","complete_down","controls","messages",
          "short_up","short_down","wire","net","net8","net32","terminal","response_updates")
GRAPH = ("seeds","trials","answers_unique","daily_edges","daily_active","different",
         "edges","active","peak","squares")


def compact(current,older,code):
    rows = []
    for j,(now,before) in enumerate(zip(current["panels"],older["panels"],strict=True)):
        values = {}
        for key,data in now["methods"].items():
            counts = dict(zip(current["fields"],data["counts"],strict=True))
            values[key] = [counts[k] for k in RETAIN]+data.get("graph",[0]*len(GRAPH))
        for key,previous in (("gate","gate"),("private","past_private"),("all","past_notify")):
            a = current["rules"].index(key)
            b = older["rules"].index(previous)
            for x,y in zip(now["observed"],before["observed"],strict=True):
                check(x is None and y is None or (x and y and x[:2]==y[:2] and x[2][a]==y[2][b]),"old events")
            old = before["methods"][previous]
            check(old["rewards"]==now["methods"][key]["rewards"],"old payments")
            if key!="gate":
                check([code[previous][j][k][2] for k in ("up","down")]==
                      [values[key][8],values[key][9]],"old short sizes")
            for i,field in enumerate(older["fields"]):
                if field not in ("wire","net","net8","net32","ceiling"):
                    check(old["counts"][i]==now["methods"][key]["counts"][i],"unchanged control")
        rows.append(dict(values=values,events=[e[2] for e in now["observed"] if e]))
    return dict(fields=list(RETAIN+GRAPH),policies=current["rules"],rows=rows,receipt=digest(current))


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
    reverse = bool(int(order))
    times = dict(reverse=int(reverse), units="ns [wall,cpu]")
    out = dict(source=source, previous=digest(witness),comparison=digest(synergy),half=digest(previous),short=digest(coded))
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
        out[name] = dict(observed=compact(observed,archive[name]["observed"],coded[name]),physical=physical)
    times["total"] = elapsed(t)
    Path(clock_path).write_bytes(encode(times)+b"\n")
    return out


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
