"""Independent checks by a precision-ordered prefix statistic of each arm."""
from bisect import bisect_right
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from ..student_teacher_crossreplace import audit as ref

HERE = Path(__file__).parent
check = ref.check
CONTROLS = ("0/three","3/three")+tuple(
    f"{k}/{role}" for role in ("gpt","o4","claude") for k in range(4))
ACTIVE = ("1/three","2/three")
KEYS = ("E","P","D","X")
ZERO,FOUR = F(0),F(4)


def true_mass(owners):
    pos,neg = Counter(),Counter()
    for account in owners:
        n = sum(account.values())*len(owners)
        for (code,y),value in account.items():
            (pos if y in (2,3) else neg)[code]+=F(value,n)
    return pos,neg


def extract(mapping,truth,indices):
    pos,neg = truth
    partitions = [defaultdict(Counter) for _ in KEYS]
    for code,(_,forecasts) in mapping.items():
        for i in indices:
            before,current = forecasts[i]
            c,q = before[0],current[0]
            for j,key in enumerate((q[-1],q,q+c,q+c+(code,))):
                partitions[j][key][code] += 1
    weights = {}
    for k,part in zip(KEYS,partitions,strict=True):
        scores = []
        for multiplicity in part.values():
            values = tuple(sum(F(pop[x]*n,len(indices)) for x,n in multiplicity.items())
                           for pop in (pos,neg))
            scores.append(values)
        weights[k] = sorted(scores)
    return weights


def curve(masses,record):
    pairs = sorted(masses)
    check(ref.ref.sign(pairs)==record["digest"])
    check(len(pairs)==record["entries"] and sum(a+b for a,b in pairs)==1)
    check(sum(a>0 and b>0 for a,b in pairs)==record["overlap"])
    check(sum(a for a,b in pairs if b)==F(record["covered_positive"]))
    check(sum(a for a,b in pairs if a*4<=b)==F(record["inactive_positive"]))
    check(sum(a*4>b for a,b in pairs)==record["useful"])
    # Every tied precision switches together. At least 20% is required to help.
    mass = Counter()
    for a,b in pairs:
        mass[a/(a+b)] += a+b
    keys = sorted(5*q-1 for q in mass if 5*q>1)
    left = sum(a for a,b in pairs if 4*a>b)
    right = sum(b for a,b in pairs if 4*a>b)
    stats = [(4*left-right,-(left+right))]
    for z in keys:
        q = (1+z)/5
        left -= q*mass[q]
        right -= (1-q)*mass[q]
        stats.append((4*left-right,-(left+right)))
    check(stats[-1]==(0,0) and stats[0][0]==F(record["saving"]))
    return keys,stats


def val(pair,t):
    breaks,lines = pair
    start,slope = lines[bisect_right(breaks,t)]
    return start+t*slope


def control_knots(a,b):
    union = sorted({ZERO,FOUR,*a[0],*b[0]})
    candidates = []
    for x,y in zip(union,union[1:]):
        left = val(a,x)-val(b,x)
        right = val(a,y)-val(b,y)
        if left*right<0:
            candidates.append(x+(y-x)*left/(left-right))
    return candidates


def check_prices(series,record):
    best = max(val(series[k],ZERO) for k in CONTROLS)
    check(best==F(record["best"])==val(series[record["control"]],ZERO))
    # Search for one fixed control beating every candidate throughout [0,4].
    # More generally the control envelope can change at hinges and crossings.
    witnesses = []
    for k in CONTROLS:
        points = {ZERO,FOUR,*series[k][0]}
        if all(val(series[k],t)>=val(series[c],t) for t in points for c in ACTIVE):
            witnesses.append((len(points),k))
    if witnesses:
        n,k = min(witnesses)
    else:
        points = {ZERO,FOUR}
        for i,k in enumerate(CONTROLS):
            points.update(series[k][0])
            for other in CONTROLS[:i]:
                points.update(control_knots(series[k],series[other]))
        for t in points:
            check(max(val(series[k],t) for k in CONTROLS)>=max(val(series[c],t) for c in ACTIVE))
        n,k = len(points),None
    for item in record["compare"].values():
        check(not item["positive"] and F(item["maximum"][0])==0)
    return dict(single_control=k,knots=n,all_single_controls=[k for n,k in sorted(witnesses)])


def certify(repo,d,models,sizes,locked,given):
    mapping,users = ref.archive(repo,d,models,locked)
    positive,negative = true_mass(users)
    coarse = sorted((positive[x],negative[x]) for x in mapping)
    base = curve(coarse,given["raw_H"])
    cohorts = defaultdict(list)
    for i,(src,_,t) in sizes.items():
        k = sum(bool(j)==(d=="airline") for j in src)
        label = {"000":"gpt","111":"claude","222":"o4"}.get(t,"three")
        cohorts[f"{k}/{label}"].append(i)
    curves = defaultdict(dict)
    for label,indices in cohorts.items():
        data = extract(mapping,(positive,negative),indices)
        for tag,pairs in data.items():
            curves[tag][label] = curve(pairs,given["index"][label][tag])
        check(curves["X"][label]==base)
    return {k:check_prices(row,given["prices"][k]) for k,row in curves.items()}


def run(repo):
    tick = process_time_ns(),perf_counter_ns()
    raw = (HERE/"results.json").read_bytes()
    answers = json.loads(raw)
    bodies = {k:(ref.HERE/(k+".json")).read_bytes() for k in ("actions","models")}
    check(sha256(bodies["actions"]).hexdigest()==answers["files"]["actions"])
    models,loads = ref.reconstruct(repo,json.loads(bodies["models"]))
    locks = json.loads(bodies["actions"])["domains"]
    output = {d:certify(repo,d,models,loads,row,answers["domains"][d]) for d,row in locks.items()}
    check(all(not v for config in answers["intersection"].values() for v in config.values()))
    return dict(digest=sha256(raw).hexdigest(),witnesses=output),dict(total=[
                       process_time_ns()-tick[0],perf_counter_ns()-tick[1]])


if __name__=="__main__":
    check(len(sys.argv)==3)
    result,timing = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(timing,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,indent=2))
