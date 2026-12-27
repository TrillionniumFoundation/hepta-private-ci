"""Can random selection of intact E6 endpoints restore non-regression?"""
from fractions import Fraction as F
from hashlib import sha1,sha256
from itertools import product
import json
import sys
import subprocess as sp
from .verify import require

TIP = "8308c4311be34fd59997d52ecc6ed3e7db662fb5"
ROOT = "research/wsp_continuation_20261226_29b5/"
PINS = {
    "holdout/PAIRED_STATISTICS.json":"075e3db10539b16b4b104fb94f843b69bdfb2003",
    "holdout/EMPIRICAL_POOLED_ENCLOSURES.json":"af36f20981bef4698f09a742f9fd4a0197e9cbdc",
    "comparison/DIRECT_ADAM_PUBLIC_AUDIT.json":"cd3787998eee2ce9605beea0650102aece68456c",
}
GROUPS = ("iid","ood","pooled")
LAWS = ("learned","independent")
ENDPOINTS = ("e6","adam","direct")
PAIRS = (("direct","e6"),("adam","e6"),("direct","adam"))
METRICS = ("mean","calls","risk","J")


def load(trees,objects):
    def git(root,*args):
        return sp.check_output(["git","--no-lazy-fetch","-C",root,*args])
    docs = []
    for name,key in PINS.items():
        require(git(trees,"rev-parse",TIP+":"+ROOT+name).strip().decode()==key,"snapshot")
        raw = git(objects,"cat-file","blob",key)
        require(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==key,"object")
        docs.append(json.loads(raw))
    return docs


def sub(x,y):
    return x[0]-y[1],x[1]-y[0]


def gate(lower):
    return lower["J"]>0 and all(lower[k]>=0 for k in METRICS)


def check(stats,emp,training):
    require(stats["pairs"]==emp["pairs"]==128 and stats["interval_coordinates"]==9090
            and stats["current_population_qualification"] is False and
            emp["production_eligible"] is False,"units")
    selected = []
    for name in ENDPOINTS[1:]:
        arm = training["methods"][name]
        require(stats["binding"]["candidate_bindings"][name]==arm["candidate_checkpoint"],"binding")
        cases = arm["cases"]
        require([r["tick"] for r in cases]==list(range(6)),"ticks")
        best = max((r for r in cases if r["candidate_valid_in_saved_anchor"]),
                   key=lambda r:(r["component_gains"]["J_lower"],-r["stored_delta_L2"],-r["tick"]))
        require(best["tick"]==arm["selected_tick"]==4 and best["changed_rows"]==2,"selection")
        selected.append(best["component_gains"])
    require(selected[0]==selected[1],"training display")
    table = {}
    for row in emp["rows"]:
        g,l,k = row["cohort"],row["law"],row["label"]
        require((g,l,k) not in table and not row["population_confidence_interval"]
                and row["worlds"]==(256 if g=="pooled" else 128),"worlds")
        v = {t:tuple(map(F,row[t])) for t in METRICS}
        require(all(len(a)==2 and a[0]<=a[1] for a in v.values()),"endpoints")
        m,c,r = (v[t] for t in METRICS[:-1])
        require(v["J"]==tuple(m[i]-r[1-i]/4-c[1-i]/100 for i in (0,1)),"score")
        table[g,l,k] = v
    require(set(table)==set(product(GROUPS,LAWS,ENDPOINTS)),"all rows")
    def index(data):
        out = {(d["cohort"],d["law"],(d["candidate"],d["parent"])):d for d in data}
        require(len(data)==len(out) and set(out)==set(product(GROUPS,LAWS,PAIRS)),"all panels")
        return out
    pairs,lower = index(emp["differences"]),index(stats["summaries"])
    empirical,certified = [],[]
    record = {}
    for (g,l,(a,b)),d in pairs.items():
        s = lower[g,l,(a,b)]
        require(s["independent_observations"]==128 and not d["population_confidence_interval"],
                "independent pairs")
        x,y = table[g,l,a],table[g,l,b]
        gains = {}
        for t in METRICS:
            p,q = (x[t],y[t]) if t in ("mean","J") else (y[t],x[t])
            gains[t] = sub(p,q)
            require(gains[t]==tuple(map(F,d["improvement_intervals"][t])),"interval")
        key = "/".join((g,l,a,b))
        record[key] = gains
        ok = gate({t:v[0] for t,v in gains.items()})
        pop = gate({t:F(v) for t,v in s["lower_bounds"].items()})
        require(ok is d["empirical_joint_pass"] and pop is s["finite_sample_inequalities_pass"],"gate")
        if ok:
            empirical.append(key)
        if pop:
            certified.append(key)
    losses = {k:-x["mean"][1] for k,x in record.items() if k.endswith("/e6")}
    require(len(losses)==12 and min(losses.values())>0,"any strict non-regression escape")
    # Conservative downward rounding for display. Exact numerator and denominator preserved.
    def fmt(v):
        return dict(exact=str(v),lower_ppb=int(v*10**9))
    floors = {g:fmt(min(v for k,v in losses.items() if k.startswith(g+"/"))) for g in GROUPS}
    for l,k in product(LAWS,ENDPOINTS):
        for t in ("mean","calls"):
            a,b,p = (table[g,l,k][t] for g in GROUPS)
            require((a[0]+b[0])/2<=p[1] and p[0]<=(a[1]+b[1])/2,"consistent equal weighting")
    # Risk of the pooled law cannot be determined by averaging two CVaRs.
    gaps = {}
    for l,k in product(LAWS,ENDPOINTS):
        a,b,p = (table[g,l,k]["risk"] for g in GROUPS)
        gaps[l+"/"+k] = sub(p,tuple((x+y)/2 for x,y in zip(a,b,strict=True)))
    return dict(tip=TIP,pins=PINS,train_tick=4,train_display_equal=True,independent_pairs=128,
                empirical=sorted(empirical),finite=sorted(certified),per_activation=floors,
                loss={k:fmt(v) for k,v in sorted(losses.items())},
                cvar_pooled_minus_strata={k:list(map(str,v)) for k,v in sorted(gaps.items())},
                model_execution=False,settlement=False)


if __name__=="__main__":
    print(json.dumps(check(*load(*sys.argv[1:])),indent=2,sort_keys=True))
