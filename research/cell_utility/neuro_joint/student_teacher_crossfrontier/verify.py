"""Validate primal and dual values directly on old raw-record posterior atoms."""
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
MAIN = ("1/three","2/three")
BASE = ("0/three","3/three")+tuple(
    f"{k}/{role}" for k in range(4) for role in ("gpt","claude","o4"))
NAMES = MAIN+BASE


def rebuild(repo,expected):
    raw = {k:(ref.HERE/(k+".json")).read_bytes() for k in ("models","actions","results")}
    check({k:sha256(v).hexdigest() for k,v in raw.items()}==expected["locks"])
    models,sizes = ref.reconstruct(repo,json.loads(raw["models"]))
    lock = json.loads(raw["actions"])["domains"]
    tables = []
    for domain in ("airline","retail"):
        mapping,users = ref.archive(repo,domain,models,lock[domain])
        groups = defaultdict(list)
        for index,(env,_,teachers) in sizes.items():
            count = sum((j>0)==(domain=="airline") for j in env)
            goal = {"000":"gpt","111":"claude","222":"o4"}.get(teachers,"three")
            groups[f"{count}/{goal}"].append(index)
        hist = {}
        pairs = Counter()
        for user in users:
            for (state,y),n in user.items():
                pairs[state,y>=2] += F(n,len(users)*sum(user.values()))
        for key,ids in groups.items():
            masses = defaultdict(Counter)
            for x,(_,pred) in mapping.items():
                positive = F(pairs[x,True],len(ids))
                negative = F(pairs[x,False],len(ids))
                for i in ids:
                    q = pred[i][1][0][-1]
                    masses[q][True] += positive
                    masses[q][False] += negative
            hist[key] = [(q,w[True],w[False]) for q,w in sorted(masses.items(),reverse=True)]
        tables.append(hist)
    check(ref.ref.sign([h[k] for h in tables for k in NAMES])==expected["mass"])
    return tables


def lines(tables):
    curves = {}
    old = {}
    for k in NAMES:
        values = {q for t in tables for q,a,b in t[k]}
        jobs = []
        for q in sorted(values|{F(1),F(1,5)},reverse=True):
            pair = []
            for h in tables:
                pos = sum((p for s,p,n in h[k] if s>=q),F(0))
                neg = sum((n for s,p,n in h[k] if s>=q),F(0))
                pair.extend((4*pos-neg,pos+neg))
            if q==F(1,5):
                old[k] = tuple(pair)
            if q in values or q==1:
                jobs.append((q,tuple(pair)))
        curves[k] = jobs
    return curves,old


def evaluate(table,r,side):
    return table[side*2]-r*table[side*2+1]


def permit(arms,d,r):
    scores = [(evaluate(line,r,d),k,q) for k,series in arms.items() for q,line in series]
    return max(scores+[(F(0),"never",F(1))])


def cloud(curves,goals,r,split):
    points = {}
    for k in MAIN:
        profiles = [(q,evaluate(v,r,0)-goals[0],evaluate(v,r,1)-goals[1]) for q,v in curves[k]]
        if split:
            x,q0 = max((x,q) for q,x,y in profiles)
            y,q1 = max((y,q) for q,x,y in profiles)
            points[k,q0,q1] = x,y
        else:
            for q,x,y in profiles:
                points[k,q,q] = x,y
    return points


def identify(row):
    k,a,b = row
    return k,F(a),F(b)


def validate(points,certificate):
    pure = max(min(x,y) for x,y in points.values())
    check(min(points[identify(certificate["pure_key"])])==pure==F(certificate["pure"]))
    weights = [(points[identify(key)],F(w)) for key,w in certificate["primal"]]
    check(1<=len(weights)<=2 and min(w for p,w in weights)>0 and sum(w for p,w in weights)==1)
    avg = [sum(x[d]*w for x,w in weights) for d in range(2)]
    check(avg==[F(v) for v in certificate["gains"]])
    z = F(certificate["weight_air"])
    check(0<=z<=1 and min(avg)==F(certificate["margin"]))
    check(all(z*x+(1-z)*y<=min(avg) for x,y in points.values()))
    return len(points)


def verify_grid(part,arms,curves):
    checks = 0
    for r0,pair in part["grid"].items():
        r = F(r0)
        goal = []
        for d in (0,1):
            value,k,q = pair["controls"][d]
            check((F(value),k,F(q))==permit(arms,d,r))
            goal.append(F(value))
        for label in ("shared","per_domain"):
            points = cloud(curves,goal,r,label=="per_domain")
            checks += validate(points,pair[label])
    return checks


def continuous(part,arms,curves):
    cuts = [F(z) for z in part["cuts"]]
    check(cuts==sorted(set(cuts)) and cuts[0]==0 and cuts[-1]==4)
    # The same optimal reference line at both ends matches the whole segment.
    goals = {}
    for r in cuts:
        goals[r] = [permit(arms,d,r)[0] for d in (0,1)]
    for a,b in zip(cuts,cuts[1:]):
        for d in (0,1):
            check(permit(arms,d,(a+b)/2)[0]==(goals[a][d]+goals[b][d])/2)
    counts = {}
    for label,details in part["certificate"].items():
        checks = 0
        bounds = details["global_separator"]
        for a,b,interval in zip(cuts[:-1],cuts[1:],details["cells"],strict=True):
            if interval is None:
                check(bounds is None)
                continue
            checks += 1
            low,high = map(F,interval)
            check(0<=low<=high<=1)
            if bounds is not None:
                check(low<=F(bounds[0])<=F(bounds[1])<=high)
            for r in (a,b):
                points = cloud(curves,goals[r],r,label=="per_domain")
                for z in {low,high}:
                    check(max(z*x+(1-z)*y for x,y in points.values())<=0)
        check(checks==details["certified"])
        counts[label] = checks
    return counts


def strictly_positive(tables,curves):
    # Tight precision bound on any nonempty upper tail of the mixed scores.
    result = []
    for k in MAIN:
        side = tables[1][k]
        prefixes = []
        for i in range(1,len(side)+1):
            a = sum(v[1] for v in side[:i])
            b = sum(v[2] for v in side[:i])
            prefixes.append((a/(a+b),side[i-1][0],a,b))
        top,q,a,b = max(prefixes)
        check(top>0)
        for t,line in curves[k]:
            check(line[2]+line[3]<=5*top*line[3])
        result.append(dict(name=k,retail_thresholds=len(prefixes),maximum_precision=top,
                  threshold=q,positive=a,negative=b,miss_price_must_exceed=b/a))
    return result


def run(repo):
    start = process_time_ns(),perf_counter_ns()
    contents = (HERE/"results.json").read_bytes()
    result = json.loads(contents)
    tables = rebuild(repo,result["source"])
    curves,old = lines(tables)
    check(ref.ref.sign([curves[k] for k in NAMES])==result["curves"])
    counted = 0
    for price,records in result["bounds"].items():
        r = F(price)
        for k in NAMES:
            for d in (0,1):
                row = records[k][d]
                best = max(evaluate(v,r,d) for q,v in curves[k])
                positive = sum((max(F(0),(4-r)*a-(1+r)*b) for q,a,b in tables[d][k]),F(0))
                check(F(row["score_only"])==positive>=best==F(row["best"]))
                counted += 1
    receipts = {}
    for name in ("symmetric","fixed_controls"):
        configs = {k:(curves[k] if name=="symmetric" else [(F(1,5),old[k])]) for k in BASE}
        section = result[name]
        receipts[name] = dict(points=verify_grid(section,configs,curves),
                              intervals=continuous(section,configs,curves))
    out = dict(verified=receipts,bounds=counted,results=sha256(contents).hexdigest(),
               retail= strictly_positive(tables,curves))
    return out,dict(total=[process_time_ns()-start[0],perf_counter_ns()-start[1]])


if __name__=="__main__":
    check(len(sys.argv)==3)
    result,timing = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(timing,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,default=str,indent=2))
