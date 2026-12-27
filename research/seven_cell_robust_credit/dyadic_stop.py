"""Retrospective exclusion of all remaining T7 dyadic moves. No assessment labels."""
from fractions import Fraction as F
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile

from archive_gap import FILE, PIN, REF, weights
from catalog_prior import BETA, L, S, check, parameters


ARM = "monotone_backtracking"
EPS = F(1,10**12)
UNIT = 10**18
RADIUS = 1<<27


def data(repo):
    raw = subprocess.check_output(["git","-c","credential.helper=","show",REF+":"+FILE],cwd=repo)
    check(len(raw)==395807 and sha256(raw).hexdigest()==PIN)
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as folder:
        def get(name):
            entry, = [f for f in folder if f.name=="results/"+name]
            check(entry.isfile() and 0<entry.size<=4000000)
            return folder.extractfile(entry).read()
        train = json.loads(get("TRAINING_INPUTS.json"))
        fits = json.loads(get("FIT_RESULTS.json"))
        curves = [json.loads(line) for line in get("CANDIDATE_CURVES.jsonl").splitlines()]
    check(len(train["worlds"])==24 and len(fits)==72 and len(curves)==2229)
    for seed in range(277001,277025):
        cat = train["families"][str(seed)]
        spec = dict(r=cat["center_numerator"],den=cat["q_denominator"],gamma=cat["gamma"])
        count = weights(train["worlds"][str(seed)],spec,12)
        fit, = [v for v in fits if v["seed"]==seed and v["arm"]==ARM]
        rows = [v for v in curves if v["seed"]==seed and v["arm"]==ARM]
        yield seed,spec,count,fit,rows


def engine(spec,count,bits):
    w = 1<<bits
    def point(y):
        a = y*w
        check(int(a)==a)
        return int(a),int(a)
    def add(a,b):
        return a[0]+b[0],a[1]+b[1]
    def mul(a,b):
        z = (a[0]*b[0],a[0]*b[1],a[1]*b[0],a[1]*b[1])
        return min(z)>>bits,-((-max(z))>>bits)
    r,d,g = spec["r"],spec["den"],F.from_float(spec["gamma"])
    b,h,m = point(BETA),point(g),point(2*g)
    coef = []
    for j in (-1,0,1):
        c0,c1,t0,t1 = parameters(r,d,j)
        coef.append(tuple(map(point,((c1+c0)/2,(c1-c0)/2,(t1+t0)/2,(t1-t0)/4))))
    def evaluate(x,radius=0):
        check(-L<=x<=L and 0<=radius<=RADIUS)
        t = (max(-L,x-radius)*(w//S),min(L,x+radius)*(w//S))
        sums = [[0,0] for _ in range(3)]
        for mass,(c0,dc,y0,dy) in zip(count,coef,strict=True):
            c = add(c0,mul(t,dc))
            y = add(y0,mul(t,dy))
            d2 = (0,0)
            for _ in range(10):
                k = add(b,mul(m,y))
                check(k[0]>0)
                d2 = add(mul(k,d2),mul(m,mul(dy,dy)))
                dy = add(dc,mul(k,dy))
                y = add(c,mul(y,add(b,mul(h,y))))
            for a,z in zip(sums,(y,dy,d2),strict=True):
                a[0] += mass*z[0]
                a[1] += mass*z[1]
        return [tuple(F(i,12*w) for i in v) for v in sums]
    return evaluate


def inside(interval,reference):
    return F.from_float(reference[0])<=interval[0]<=interval[1]<=F.from_float(reference[1])


def ladder(x,step):
    check(step>0 and step<=RADIUS and step&(step-1)==0)
    widths = set()
    while step:
        for sign in (-1,1):
            widths.add(max(-L,min(L,x+sign*step))-x)
        step //= 2
    return sorted(widths-{0})


def upper(g,d):
    return g[1]*d if d>=0 else g[0]*d


def floor(t):
    return t.numerator//t.denominator


def exclude(evaluate,x,step):
    value,g,_ = evaluate(x)
    _,_,k = evaluate(x,step)
    ell = -k[1]/2
    check(ell>0 and g[0]*g[1]>0)
    cap = F(step,S)
    strength = max(abs(z) for z in g)
    def continuous(alpha):
        t = min(cap,alpha*strength/(2*ell))
        return alpha*strength*t-ell*t*t
    basic = continuous(F(1))
    relaxed = continuous(F(3,4))
    proposals = [(F(3,4)*upper(g,F(i,S))-ell*F(i*i,S*S),i) for i in ladder(x,step)
                 if upper(g,F(i,S))>0]
    proposals.sort(reverse=True)
    check(proposals and basic>=relaxed>=proposals[0][0])
    # Q18 envelope for a separate, lightweight HIA implementation.
    a = -floor(-F(3,4)*strength*cap*UNIT)
    b = floor(ell*cap*cap*UNIT)
    check(abs(x)+step<=L)
    u,v = a,b
    qmax = u-v
    for _ in range(step.bit_length()-1):
        u = (u+1)//2
        v //= 4
        qmax = max(qmax,u-v)
    check(F(qmax,UNIT)>=proposals[0][0])
    checked = 0
    stop = True
    for bound,i in proposals:
        if bound<EPS:
            break
        movement = F(i,S)
        lo,hi = evaluate(x+i)[0]
        checked += 1
        high = hi-value[0]+upper(g,-movement)/4
        low = lo-value[1]-upper(g,movement)/4
        check(low<=high)
        if high>=EPS:
            check(low>=EPS)
            stop = False
            break
    check(not basic<EPS or relaxed<EPS)
    check(not relaxed<EPS or proposals[0][0]<EPS)
    check(not proposals[0][0]<EPS or stop)
    return dict(x=x,step=step,basic=basic<EPS,continuous=relaxed<EPS,
                discrete=proposals[0][0]<EPS,rounding=qmax<UNIT//10**12,certified=stop,
                basic_up=-floor(-basic*UNIT),continuous_up=-floor(-relaxed*UNIT),
                discrete_up=-floor(-proposals[0][0]*UNIT),native_up=qmax,
                trials=checked,linear=a,quadratic=b)


def audit(seed,spec,count,fit,rows,bits):
    evaluate = engine(spec,count,bits)
    jobs = []
    x = 0
    step = RADIUS
    due = True
    for pos,row in enumerate(rows):
        if due:
            jobs.append(dict(used=pos,**exclude(evaluate,x,step)))
        check(row["candidate_index"]==pos+1 and row["parameters_q32"]==[x,x])
        check(row["step_q32"]==step and type(row["accepted"])==bool)
        value,g,_ = evaluate(x)
        check(inside(value,row["current_interval"]["utility"]))
        check(inside(g,row["current_interval"]["tied_derivative"]))
        delta = row["native_delta_q32"][0]
        check(abs(delta)==step and row["native_delta_q32"]==[delta,delta])
        y = max(-L,min(L,x+delta))
        check(y!=x and row["candidate_parameters_q32"]==[y,y])
        trial,slope,_ = evaluate(y)
        check(inside(trial,row["candidate_interval"]["utility"]))
        check(inside(slope,row["candidate_interval"]["tied_derivative"]))
        increment = F(y-x,S)
        arm = row["acceptance"]
        diff = (trial[0]-value[1],trial[1]-value[0])
        dot = (-upper(g,-increment),upper(g,increment))
        check(inside(dot,arm["directional_derivative_interval"]))
        check(inside(diff,arm["training_improvement_interval"]))
        check(row["accepted"]==arm["certified_acceptance"])
        if row["accepted"]:
            check(dot[0]>0 and diff[0]>=dot[1]/4+EPS)
            x = y
        else:
            step = max(1,step//2)
        check(step==row["next_step_q32"] and row["next_parameters_q32"]==[x,x])
        due = row["accepted"]
    check(len(rows)<=48 and 2*len(rows)==fit["native_calls"])
    check(fit["parameters_q32"]==[x,x])
    for job in jobs:
        if job["certified"]:
            check(job["x"]==x and not any(r["accepted"] for r in rows[job["used"]:]))
    def used(key):
        return next((v["used"] for v in jobs if v[key]),len(rows))
    return dict(seed=seed,original=len(rows),target=x,
                calls={key:2*used(key) for key in RULES},jobs=jobs)


RULES = ("basic","continuous","discrete","rounding","certified")


def compute(repo,bits):
    families = [audit(*args,bits) for args in data(repo)]
    calls = 2*sum(f["original"] for f in families)
    check(calls==1754)
    summary = {k:dict(calls=sum(f["calls"][k] for f in families),
                      no_saving=[f["seed"] for f in families if f["calls"][k]==2*f["original"]])
               for k in RULES}
    return dict(source=PIN,original_calls=calls,summary=summary,checks=sum(len(f["jobs"]) for f in families),
                extra_point_queries=sum(j["trials"] for f in families for j in f["jobs"]),families=families)


if __name__=="__main__":
    answer = compute(Path(sys.argv[1]),int(sys.argv[2]))
    fields = sorted(answer["families"][0]["jobs"][0])
    for family in answer["families"]:
        family["jobs"] = [[job[k] for k in fields] for job in family["jobs"]]
    answer["fields"] = fields
    print(json.dumps(answer,sort_keys=True,separators=(",",":")))
