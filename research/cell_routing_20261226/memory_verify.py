"""Review all sealed checkpoint rows and cache controls without private data."""
import json
from math import isfinite,fsum
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRIAL = "0913b49d85899aadf8905c425214d6e7b3fc15dde8a216b3d49705a3b3cafc92"
FIT = "6378aa69c9ea5c3909df876bc065fb1c606d63077b65c67a2bbcc2d49407d713"
PLAN = "46aa34bcf00df1ae6caa8865e690bd240e61769b"
LOCK = "b79f99ff2ed30b19e0e8c5cad108bc3a42bf6d64"
PRIOR = "d972b5651e0d903506e00fd7dab2df0f83c9810c6ec35c7aa551c22518e0dbbc"
SEEDS = (2963,2965,2967)
KEYS = ("fast_baseline","duration_spectrum","hybrid_fast_slow","gru29")
TAGS = ("original","remaining")


def check(cond):
    if not cond:
        raise ValueError("memory evidence")


def digest(name):
    return sha256((HERE/name).read_bytes()).hexdigest()


def read(name,h):
    check(digest(name)==h)
    return json.loads((HERE/name).read_bytes())


def window(a,n):
    check(len(a)==4)
    for v in a:
        check(len(v)==11 and all(isfinite(z) for z in v) and v[0]>0)
        for j in (1,6):
            check(0<=v[j+1] and 0<=v[j+2] and v[j+1]+v[j+2]<=n and
                  v[j+3]-1.e-11<=v[j]<=v[j+4]+1.e-11)
    return min(v[j] for v in a[2:] for j in (1,6)),min(v[j] for v in a[2:] for j in (4,9))


def audit():
    x = read("memory_trial.json",TRIAL)
    fit = read("memory_fit.json",FIT)
    check(x["fit"]==FIT and x["lock"]==LOCK and x["plan"]==fit["plan"]==PLAN and
          x["seal"]==fit["seal"] and x["original"]==PRIOR and
          x["source"]==fit["source"] and not x["production"] and not x["settlement"])
    for a in (x,fit):
        for k,h in a["scripts"].items():
            check(digest(k)==h)
    check(x["lags"]==[0,32,128,256] and x["targets"]==173278 and fit["targets"]==26149
       and fit["alphas"]==[4,16,64,256] and fit["keys"]==x["keys"]>0 and
       x["alpha"]==fit["alpha"]==fit["alphas"][fit["validation"].index(min(fit["validation"]))]
       and fit["mix"]==[0.,1/64,1/16,.25,.5,1.] and x["train_ns"]>0 and x["book_ns"]>0)
    expected = set()
    controls = {}
    for k,n in zip(TAGS,(128,317),strict=True):
        row = x["groups"][k]
        check(row["n"]==n and row["chapters"]>1 and 0<=row["identity"]<=n and
              0<=row["training_matches"]<=n)
        for name in ("static","cache","clear"):
            expected.add(k+"_"+name)
            vals = window(row[name],n)
            if name=="cache":
                controls[k] = vals
            else:
                check(all(v[j]==0 for v in row[name][2:] for j in (1,2,3,6,7,8)))
    checks = []
    fast = {v["seed"]:v["original"] for v in x["rows"] if v["key"]=="fast_baseline"}
    for pair,r,f in zip(((s,k) for s in SEEDS for k in KEYS),x["rows"],fit["rows"],strict=True):
        s,k = pair
        check(pair==(r["seed"],r["key"])==(f["seed"],f["key"]) and f["check"]==r["check"] and
              len(f["grid"])==6 and abs(f["grid"][0]-min(fit["validation"]))<1.e-12 and
              f["beta"]==fit["mix"][f["grid"].index(min(f["grid"]))]==r["beta"]==1/16 and
              r["prefix_error"]<2.e-7 and r["book_error"]<2.e-7 and
              r["book_ns"]>0 and abs(r["original"]-r["neural"])<1.e-6)
        mix = []
        raw = []
        for tag in TAGS:
            for part,dst in (("mix",mix),("raw",raw)):
                name = tag+"_"+part
                expected.add(k+"_"+str(s)+"_"+name)
                dst.append(window(r[name],x["groups"][tag]["n"]))
        checks.append(dict(seed=s,key=k,loss=r["mix"],min_gap=min(z[0] for z in mix),
              min_delete=min(z[1] for z in mix),vs_cache=x["cache"]-r["mix"],
              vs_fast=fast[s]-r["mix"],raw_min=min(z[0] for z in raw),
              passed=r["mix"]<min(x["baseline"],fast[s]) and min(z[0] for z in mix)>0))
    check(set(x["vectors"])==expected and all(len(h)==64 for h in x["vectors"].values()))
    both = min(v[0] for v in controls.values())>0 and x["cache"]<min(x["baseline"],*fast.values())
    return dict(plan=PLAN,lock=LOCK,trial=TRIAL,checks=checks,controls=controls,
        book=dict(bigram=x["baseline"],static=x["static"],cache=x["cache"]),
        primary=both and all(a["passed"] for a in checks if a["key"]=="hybrid_fast_slow"),
        cache_pass=both,original_windows=12*128*4,
        max_error=max(max(a["book_error"],a["prefix_error"]) for a in x["rows"]),
        production=False,settlement=False)


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True,separators=(",",":"),allow_nan=False))
