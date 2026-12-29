"""Bind the native replay to every frozen expert stream and numerical result."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from prefix_build import program,PLAN,check,digest
from prefix_machine import C,MANIFEST
from prefix_evaluate import ALL
from prefix_verify import STREAMS,RESULT,verify

ROOT = Path(__file__).resolve().parent
NATIVE = "8776f3daf1df10d765c6a79a67aed6b0c82a43d2c5fef3365395732e947bdfb0"
ORDER = "HCCHCHHC"


def read(name,expected):
    path = ROOT/name
    check(digest(path)==expected,name)
    return json.loads(path.read_bytes())


def summary(rows):
    totals = [sum(r["ns"][i] for r in rows) for i in range(len(ORDER))]
    check(min(totals)>0 and all(len(r["ns"])==len(ORDER) and
          all(type(x) is int and x>0 for x in r["ns"]) for r in rows),"time")
    group = {k:[ns for v,ns in zip(ORDER,totals,strict=True) if v==k] for k in "HC"}
    quotients = [(totals[i]/totals[i+1] if ORDER[i]=="H" else totals[i+1]/totals[i])
                 for i in range(0,8,2)]
    n = sum(r.get("targets",r.get("n")) for r in rows)
    return dict(targets=n,nanos=totals,mean_ns_per_step={k:round(sum(v)/4/n,5)
                for k,v in group.items()},ratio=round(sum(group["H"])/sum(group["C"]),6),
                pairs=list(map(lambda x:round(x,6),quotients)),median=round(median(quotients),6))


def audit():
    prior = verify()
    trial = read("prefix_native.json",NATIVE)
    build = read("prefix_image.json",MANIFEST)
    proof = trial["images"]
    raw = read("prefix_streams.json",STREAMS)
    old = read("prefix_results.json",RESULT)
    check(trial["plan"]==proof["plan"]==build["plan"]==PLAN and
          trial["scores"]==RESULT and trial["streams"]==STREAMS and trial["order"]==ORDER and
          trial["source"]==digest(ROOT/"prefix_native.py") and
          proof["machine"]==digest(ROOT/"prefix_machine.py") and
          build["source"]==digest(ROOT/"prefix_build.py") and proof["image"]==MANIFEST and
          build["image"]["source"]==sha256(program()).hexdigest() and
          proof["c_source"]==C==digest(ROOT/"prefix_ref.c"),"source")
    check(trial["probes"]==dict(valid=4,invalid=65,steps=16390),"probe counts")
    n = batches = messages = hits = 0
    rows = trial["rows"]
    for stream,base,r in zip(raw["rows"],old["rows"],rows,strict=True):
        k = r["panel"]
        check((stream["seed"],stream["key"])==(r["seed"],k)==(base["seed"],base["key"]) and
              r["input"]==stream["values"] and r["targets"]==stream["targets"] and
              r["sequences"]==raw["groups"][k]["rows"],"coverage")
        check(abs(base["nll"][ALL.index("full_share")]-r["nll"])<1.e-10 and
              r["max_abs"]==r["max_relative"]==r["max_sequence_error"]==0 and
              r["targets"]==r["exact"] and r["batches"]*16384>=r["targets"],"numerical")
        n += r["targets"]
        batches += r["batches"]
        messages += r["sequences"]
        hits += r["exact"]
    check(n==hits==prior["targets"] and messages==prior["requests"],"totals")
    check([z["n"] for z in trial["timing_probes"]]==[1,8,64,512,4096,16384],"sizes")
    return dict(source=NATIVE,order=ORDER,batches=batches,rows=len(rows),steps=n,
                messages=messages,numpy_exact=hits,all=summary(rows),
                by_panel={k:summary([r for r in rows if r["panel"]==k]) for k in raw["groups"]},
                sizes=[summary([r]) for r in trial["timing_probes"]],
                training_speedup=False,settlement=False)


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True,separators=(",",":"),allow_nan=False))
