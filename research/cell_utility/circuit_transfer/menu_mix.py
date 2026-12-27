"""Risk-aware routing from pinned public reports. This does not run an E6 actor."""
from fractions import Fraction as F
from pathlib import Path
import json
import sys
from scan82 import HERE,check,read

EPS = F(1,10**9)
METRICS = ("mean","risk_reduction","calls_reduction","J")
RATES = ("0","0.0001","0.001","1")


def load(path):
    pin = json.loads((HERE/"main195.json").read_bytes())
    name,h = [(n,h) for n,s,h in pin["tree_delta"] if n.endswith("/composition_counterexample/RESULT.public.json")][0]
    data = json.loads(read(path/name,h),parse_float=F)
    check(not data["production_adoption"] and not data["population_quality_proven"])
    return data["metrics_display"]


def improvements(ref,arm):
    return (arm["mean"]-ref["mean"],ref["risk"]-arm["risk"],
            ref["calls"]-arm["calls"],arm["J"]-ref["J"])


def check_data(metrics):
    for name in ("B17","Q46","composed","E6"):
        r = metrics[name]
        check(abs(r["eta"]+20*r["hinge"]-r["risk"])<=22*EPS)
        check(abs(r["J"]-r["mean"]+r["risk"]/4+r["calls"]/100)<=3*EPS)
        check(r["hinge"]>=0 and r["calls"]>=0)
    base = metrics["E6"]
    check(improvements(base,metrics["composed"])[0]<-2*EPS)
    maxima = [max(a,b) for a,b in zip(improvements(base,metrics["B17"]),improvements(base,metrics["Q46"]))]
    check(min(maxima)>0)
    return maxima


def safe_bound(m,p,fee=F(0),eps=EPS):
    check(0<=p<=1 and fee>=0 and eps>=0)
    arms = (m["B17"],m["Q46"])
    base = m["E6"]
    active = [(a,w) for a,w in zip(arms,(p,1-p)) if w]
    mean = sum(w*a["mean"] for a,w in active)-base["mean"]-2*eps
    calls = base["calls"]-sum(w*a["calls"] for a,w in active)-fee-2*eps
    # Evaluate both loss distributions at one upper bound on both minimizers.
    t = max(a["eta"] for a,w in active)+eps
    upper = sum(w*(a["risk"]+eps+t-(a["eta"]-eps)) for a,w in active)
    risk = base["risk"]-eps-upper
    return mean,risk,calls,mean+risk/4+calls/100


def policy(slot,count):
    # Caller supplies a uniform byte once per episode. No state or label is read.
    if type(slot) is not int or type(count) is not int or not (0<=slot<256 and 0<=count<=256):
        raise ValueError("expected a byte and an integer threshold")
    return "B17" if slot<count else "Q46"


def audit(m):
    maxima = check_data(m)
    def row(j,fee):
        values = safe_bound(m,F(j,256),fee)
        ratio = min(a/b for a,b in zip(values,maxima))
        return ratio,values
    def render(j,fee):
        ratio,values = row(j,fee)
        return dict(count=j,min_relative=float(ratio),lower=dict(zip(METRICS,map(float,values))),
                    strict=bool(min(values)>0))
    table = {}
    for text in RATES:
        fee = F(text)
        selected = max(range(257),key=lambda j:row(j,fee)[0])
        valid = [j for j in range(257) if min(row(j,fee)[1])>0]
        table[text] = dict(best=render(selected,fee),half=render(128,fee),eligible=len(valid),
                          range=[min(valid),max(valid)] if valid else [])
    choice = table["0"]["best"]["count"]
    def limit(j):
        a,r,c,u = row(j,F(0))[1]
        return min(c,100*u) if min(a,r)>0 else F(0)
    maximal = max(range(257),key=limit)
    return dict(fees=table,zero_fee_rule_limit=str(limit(choice)),max_fee_limit=str(limit(maximal)),
                max_fee_count=maximal,production=False,reward=False,scope="conditional historical distribution only")


if __name__=="__main__":
    print(json.dumps(audit(load(Path(sys.argv[1]))),sort_keys=True,separators=(",",":")))
