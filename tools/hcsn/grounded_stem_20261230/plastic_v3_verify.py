"""Replay evidence bindings, not the physical model. Standard library only."""
from hashlib import sha256
import json
from pathlib import Path
from tools.hcsn.grounded_stem_20261230 import plastic_fast_verify as fast

HERE = Path(__file__).resolve().parent
BASE = fast.HERE
LEDGER = "fe159d487249b902d33dc9eb67f1d7069cfedf4d6fd15605a68222c7058caa4f"
FORMAT = "hepta.plastic.recovery.v3"
need = fast.need
digest = fast.old.digest
FILES = ("plastic_v3.py", "plastic_v3_pair.py", "plastic_v3_meter.c", "plastic_v3_verify.py")
FIELDS = ("latency","queue","rss","transient","state","python_us","commit_us",
          "independent_us","flat_both_us","total_us")


def checksum(path):
    return sha256(path.read_bytes()).hexdigest()


def pins():
    return {name:checksum(HERE/name) for name in FILES}


def limits(obs):
    need(len(obs)==32, "sample count")
    ranks = {}
    for key in FIELDS:
        values = sorted(x[key] for x in obs)
        need(all(type(x)==int and x>=0 for x in values), "invalid resource sample")
        ranks[key] = dict(p50=values[15],p95=values[30],p99=values[31])
    v = ranks["latency"]
    return dict(nearest_rank=ranks,
                p95=v["p95"]<=1_000_000, p99=v["p99"]<=5_000_000,
                transient=ranks["transient"]["p99"]<=128<<20,
                rss=ranks["rss"]["p99"]<=2<<30, checkpoint=ranks["state"]["p99"]<=8192,
                queue=ranks["queue"]["p99"]<=1_000_000,
                write_amplification_measured=False)


def ishash(s):
    return isinstance(s,str) and len(s)==64 and len(bytes.fromhex(s))==32 and int(s,16)>0


def prior():
    fast.verify()
    old = json.loads((BASE/"plastic_results.json").read_bytes())
    ref = json.loads((BASE/"plastic_fast_results.json").read_bytes())["fast"]
    need(ref["ledger_sha256"]==digest(ref["ledger"])==LEDGER, "ledger")
    return old,ref


def verify(d):
    old,ref = prior()
    need(d["format"]==FORMAT and d["source"]==old["source"] and d["code"]==pins(), "source")
    need(d["mode"] in ("sequential","paired") and d["native"]==old["native"]
         and d["admission"] is False and d["device_actions"]==0
         and d["independent_observer"] is False and d["tracemalloc"] is False, "scope")
    need(d["ledger"]==LEDGER and d["base"]==old["base"] and d["warm14"]==old["warm14"]
         and d["reset"]==old["base"] and d["negative"]==ref["negatives"], "physical baseline")
    need(d["spec"]["ece"]==928571 and d["spec"]["far"]==1000000
         and d["spec"]["observations"]==old["history"] and d["spec"]["weights"]==d["base"]
         and d["spec"]["model"]==digest([d["code"],d["pins"],LEDGER,d["mode"],d["base"]]),
         "model binding")
    need(d["limits"]==limits([x["cost"] for x in d["rows"]]), "resource summary")
    need(d["controls"]==(dict(swapped=True,independent=True,distinct_later_object_rejected=True)
         if d["mode"]=="paired" else None), "batch control")
    both,split = d["meter_test"]
    need(3_000_000 <= both["peak"] < 3_100_000 and 2_000_000 <= split["peak"] < 2_100_000
         and min(both["numpy_peak"],split["numpy_peak"])>=2_000_000, "meter control")
    need(set(d["journals"])=={"learning.journal","learning.witness"}
         and all(ishash(x) for x in d["journals"].values()),"journal bindings")
    prev = d["warm_hidden"]
    need(ishash(prev), "initial hidden state")
    subjects,receipts = set(),set()
    for r,blocked,flat in zip(d["rows"],ref["ledger"]["rows"],old["rows"],strict=True):
        a,b,c = r["artifact"],r["receipt"],r["cost"]
        h = a["hidden"]
        need(a["frame"]=={k:blocked[k] for k in ("case","table","slot","before","after","restored",
             "table_sha256","changed")} and r["replayed"]==blocked["replayed"]
             and len(a["error"])==2 and max(a["error"])<.25 and min(a["error"])>=0,
             "physical block")
        need(len(h)==2 and prev==h[1] and h[0]!=h[1] and ishash(h[0]) and r["full"]==h,
             "independent exact hidden state")
        prev=h[0]
        need(r["flat"]==[flat["before"],flat["after"]] and r["metric"]==flat,
             "full SHA or metrics")
        need(b["metric_values"]==flat["metric"] and ishash(b["record"]) and ishash(b["observation"])
             and ishash(r["subject"]) and ishash(a["request"]) and digest(a)==r["sent"], "receipt")
        subjects.add(r["subject"])
        receipts.add(b["record"])
        usage=a["usage"]
        need(c["rss"]==a["rss"]>0 and c["transient"]==usage["peak"]>=8<<20 and
             min(usage["numpy_allocations"],usage["python_allocations"],usage["numpy_peak"])>0
             and max(usage["numpy_peak"],usage["python_peak"],usage["live"])<=usage["peak"]<=
             min(usage["requested"],usage["python_peak"]+usage["numpy_peak"]),"meter")
        need(c["total_us"]>=c["commit_us"]>=c["latency"]>=c["python_us"]>0
             and min(c["independent_us"],c["flat_both_us"],c["state"])>0,"timing")
    need(len(receipts)==len(subjects)==32, "unique receipts")
    return dict(mode=d["mode"],requests=32,metrics=160,full_hidden_pairs=32,
                limits=d["limits"],admission=False)


if __name__=="__main__":
    import sys
    paths = list(map(Path,sys.argv[1:])) or [HERE/("plastic_v3_"+m+".json")
                                           for m in ("sequential","paired")]
    for path in paths:
        print(json.dumps(verify(json.loads(path.read_bytes())),sort_keys=True))
