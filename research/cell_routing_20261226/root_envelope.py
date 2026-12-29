"""Infer lower limits of a fixed, uncapped e-mixture from public sums and signs.

No sample order, classifier, generator or world output is used. Floating
arithmetic only suggests adjacent grid points. Integer arithmetic proves both.
"""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from math import lcm, log, exp
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
DEFAULT = HERE.parent/"wsp_continuation_20261226_29b5"/"root_terminal_32768"
PINS = {
    "ROOT_TERMINAL_SUMMARY.public.json":"b348848bdd7f7aad13dfba0a2a6141bb2b73bacccc458dca7341aec05a5704a4",
    "STATISTICS.public.json":"b48097b623cdc5a3d7cb9615b15623e15817dd926cd83b153435d7f1e907bda4",
    "RESULT.public.json":"3532c281f0099f73b74b6b7150b4419efacc2131f333539a2bd9bca7eadc719e",
    "root_scope_run.py":"7d2c2a53ceda0168aa3b3645e93e4c297d2a0e308ee46cd9a7c2ffef4b61c749",
    "root_scope_core.py":"27adc371e5b2816b8fd8fba4e080e0a91d677f1d880f60f4ca6af665fcba8165",
}
MEAN = tuple(F(x,16) for x in (1,2,4,8,12,14,15))
TAIL = tuple(F(x,32) for x in (1,2,4,8,16,24))
LAWS = ("learned","independent")
N,THRESHOLD,GRID,UNIT = 32768,10000,10**8,10**12


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def pinned(root):
    data = []
    for name,digest in PINS.items():
        raw = (Path(root)/name).read_bytes()
        require(sha256(raw).hexdigest()==digest,"pin "+name)
        if name.endswith(".json"):
            data.append(json.loads(raw))
    return data


def extreme(n,total,signs=None):
    """Most spread support in the closure. Extra zeros may be limits of strict signs."""
    require(type(n) is int and n>0 and type(total) in (int,F),"exact total")
    counts = Counter()
    def split(magnitude,limit,sign):
        require(magnitude>=0,"magnitude")
        full,rem = divmod(F(magnitude),limit)
        counts[sign*limit] += full
        if rem:
            counts[sign*rem] += 1
    if signs is None:
        require(0<=total<=n,"unit interval")
        split(total,1,1)
    else:
        require(set(signs)=={"negative","zero","positive"} and
                all(type(x) is int and x>=0 for x in signs.values()) and
                sum(signs.values())==n,"sign partition")
        pos,neg = signs["positive"],signs["negative"]
        negative = min(F(2*neg),F(2*pos)-total)
        positive = total+negative
        require(0<=positive<=2*pos and 0<=negative<=2*neg and
                (positive>0)==(pos>0) and (negative>0)==(neg>0),"sign feasibility")
        split(negative,2,-1)
        split(positive,2,1)
    counts[0] += n-sum(counts.values())
    require(min(counts.values())>=0 and sum(x*m for x,m in counts.items())==total,"extreme sum")
    return {x:m for x,m in sorted(counts.items()) if m}


def factor(x,c,a,u):
    return 1-c+c*(x-a)/(u-a)


def suggest(values,lower,bets):
    """Untrusted search. Endpoints always stay in the open test domain."""
    lo = lower*GRID+1
    hi = (1 if lower==0 else 2)*GRID-1
    while lo+1<hi:
        j = (lo+hi)//2
        logs = [sum(m*log(float(factor(x,c,lower,F(j,GRID)))) for x,m in values.items())
                for c in bets]
        if max(logs)>20 or sum(map(exp,logs))>=THRESHOLD*len(bets):
            lo = j
        else:
            hi = j
    return lo


def scaled(values,lower,bets,u):
    """Floor of exact uncapped mixture times UNIT, without rational powers per step."""
    require(lower<u<(1 if lower==0 else 2) and bets and all(0<c<1 for c in bets),"threshold")
    common = 1
    numerators = [1]*len(bets)
    for x,m in values.items():
        fs = [factor(F(x),c,lower,F(u)) for c in bets]
        d = lcm(*(f.denominator for f in fs))
        common *= pow(d,m)
        for j,f in enumerate(fs):
            require(f>0 and m>=1,"positive factors")
            numerators[j] *= pow(f.numerator*(d//f.denominator),m)
    return sum(numerators)*UNIT//(common*len(bets))


def invert(n,mean,signs):
    a,bets = (-2,MEAN) if signs is not None else (0,TAIL)
    values = extreme(n,mean*n,signs)
    j = suggest(values,a,bets)
    before,after = [scaled(values,a,bets,F(t,GRID)) for t in (j,j+1)]
    require(before>=THRESHOLD*UNIT>after,"uncertified grid transition")
    return dict(lower=str(F(j,GRID)),next=str(F(j+1,GRID)),e_scaled=[before,after],
                limiting_atoms=[[str(x),m] for x,m in values.items()])


def extract(summary,stats,worker):
    require(summary["observed_worlds"]=={"IID":0,"OOD":N} and
            summary["quality_passes"]==stats["quality"] and
            stats["complete"] and stats["final_endpoint_only"] and not stats["pass_latching"] and
            not stats["production_eligible"] and stats["count"]==N==worker["counts"]["worlds_complete"]
            and worker["completed"] and worker["conditional_model_passes"]==3 and
            stats["family_size"]==10 and F(stats["family_alpha"])==F(1,1000),"source scope")
    arms = {q["proposal"]:q for q in stats["quality"]}
    require(set(arms)=={"b17","ball_direct","ball_adam","full_mlp_adam"} and
            len(stats["quality"])==4,"arms")
    rows = {(r["law"],r["proposal"]):r for r in summary["rows"]}
    coordinates = {(r["law"],r["coordinate"]):r for r in stats["coordinates"]}
    require(len(rows)==len(summary["rows"])==8 and
            len(coordinates)==len(stats["coordinates"])==10,"coordinates")
    for law in LAWS:
        tail = F(summary["tail"][law]["parent_OOD_root_tail_exact"])
        for name in (*sorted(arms),"tail"):
            c = coordinates[law,name]
            bets = TAIL if name=="tail" else MEAN
            target = F(1,10) if name=="tail" else F(1,10000)
            require(c["count"]==N and tuple(map(F,c["bet_fractions"]))==bets and
                    F(c["target"])==target and F(c["alpha"])==F(1,THRESHOLD) and
                    F(c["threshold"])==THRESHOLD and c["passed"]==(F(c["mixture_lower"])>=THRESHOLD),
                    "fixed contract")
            mean = F(c["empirical_mean"])
            signs = None
            if name=="tail":
                require(tail==mean and c["passed"],"parent tail")
            else:
                r,q = rows[law,name],arms[name]
                signs = r["sign_counts"]
                require(signs==q["sign_counts"][law] and
                        mean==F(q["empirical_OOD_mean"][law])==F(r["OOD_mean_delta_exact"]) and
                        F(r["candidate_OOD_root_tail_exact"])==tail-mean/2 and
                        F(r["calls_delta_exact"])==0 and r["conditional_model_quality_pass"]==
                        q["conditional_model_quality_pass"]==(name!="b17") and
                        F(r["mixture_evalue_lower"])==F(c["mixture_lower"]),"public moment")
            yield law,name,mean,signs


def run(root):
    output = {}
    for law,name,mean,signs in extract(*pinned(root)):
        z = invert(N,mean,signs)
        output.setdefault(name,{})[law] = dict(mean=str(mean),signs=signs,**z)
    floors = {k:min(F(z["lower"]) for z in v.values()) for k,v in output.items()}
    return dict(n=N,grid=GRID,e_scale=UNIT,threshold=THRESHOLD,coordinates=output,
                min_by_law={k:str(x) for k,x in floors.items()},
                equal_mean={k:str(x/2) for k,x in floors.items() if k!="tail" and x>0},
                new_worlds=0,new_training=0,original_216_passed=0,production_eligible=False)


if __name__=="__main__":
    result = run(sys.argv[1] if len(sys.argv)>1 else DEFAULT)
    print(json.dumps(result,sort_keys=True,indent=2))
