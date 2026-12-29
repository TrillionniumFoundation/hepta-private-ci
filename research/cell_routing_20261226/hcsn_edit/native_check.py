"""Non-timing equality, numeric budgets, coverage and distinct-prefix comparisons."""
import json
from hashlib import sha256
from pathlib import Path
import statistics
import sys


def ok(x):
    if not x:
        raise ValueError("readout verification")


def clean(x):
    if isinstance(x,list):
        return [clean(i) for i in x]
    if isinstance(x,dict):
        return {k:clean(v) for k,v in x.items() if k not in ("timing","median_ns")}
    return x


def report(root):
    def read(f):
        return json.loads((root/f).read_bytes())
    build=read("native_build.json")
    a,b=read("native_trial.json"),read("native_repeat.json")
    inp=read("inputs.json")
    ok(clean(a)==clean(b))
    ok(sha256((root/"solve.hepta").read_bytes()).hexdigest()==build["program"]["source"])
    ok(sha256((root/"build_head.py").read_bytes()).hexdigest()==build["builder"])
    ok(a["image"]==build["program"]["image"]==read("synthetic.json")["image"] and
       build["replicates"]==2 and not build["active"])
    for x in (a["tests"],read("synthetic.json")):
        ok(x["known"]==2 and x["failures"]==[1]*5+[2]*3+[3]*4+[4])
        ok(len(x["random"])==5 and all(max(e,r)<1e-9 for _,e,r in x["random"]))
    names=("base","bp1","bp8","adam8")
    scores={n:[] for n in names}
    ratios=[]
    error=residual=0.
    for run in (a,b):
        ok([r["seed"] for r in run["rows"]]==[2963,2965,2967])
        per_run=[]
        for r in run["rows"]:
            ok(r["identical"] and r["predictions"]["native"]==r["predictions"]["framework"])
            ok([e["omit"] for e in r["cases"]]==[-1,0,1,2,3])
            for e in r["cases"]:
                ok(0<=e["error"]<=1e-9 and 0<=e["residual"]<=1e-9 and e["weight_changes"]==0)
                error=max(error,e["error"])
                residual=max(residual,e["residual"])
                for k,t in e["timing"].items():
                    ok(len(t)==10 and min(t)>0 and statistics.median(t)==e["median_ns"][k])
                per_run.append(e["median_ns"]["native"]/e["median_ns"]["framework"])
            ok([p["unique"] for p in r["sensitivity"]]==[11,13])
            for p,obs in zip(r["sensitivity"],r["predictions"]["native"]["panels"],strict=True):
                new=p["methods"]["closed"]
                ok(abs(new["nll"]-obs["distinct_nll"])<=1e-12 and new["hits"]==obs["distinct_hits"])
                ok(16*p["unique"]==obs["free"]["bytes"])
                if run is a:
                    for k in names:
                        old=p["methods"][k]
                        scores[k].append([old["nll"]-new["nll"],new["hits"]-old["hits"]])
            for j,n,skew,lo,scale,finite in inp[str(r["seed"])]:
                ok(-1<=j<=3 and 0<n<=33*33 and finite and lo>.01 and 0<skew<=64*2**(-52)*max(1.,scale))
        ratios.append([min(per_run),statistics.median(per_run),max(per_run)])
    return dict(max_error=error,max_residual=residual,time_ratio=ratios,unique_gains=scores,
                passed={n:sum(delta>0 and count>=0 for delta,count in v) for n,v in scores.items()})


if __name__=="__main__":
    print(json.dumps(report(Path(sys.argv[1])),allow_nan=False,sort_keys=True,separators=(",",":")))
