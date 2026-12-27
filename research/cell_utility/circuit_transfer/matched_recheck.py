"""Reproduce the matched E6/Q46 lower-bound table from the public stage floors."""
from fractions import Fraction as F
from hashlib import sha1
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
COMMIT = "526eedf7faabd14385de19c157efadeb0360357b"
SOURCES = {"strong_receipt.json":"2ed120759eef1e7fa529697a8fcf363f86cead85",
           "strong_bound.json":"04fc93c54c566f05037be6f4c76a98d9f521b11b"}
GROUPS = dict(iid=(F("1.526"),F("1.1825"),11),
              ood=(F("2.051"),F("1.11"),25),
              pooled=(F("2.051"),F("1.17625"),25))
LAWS = ["learned","independent"]
UNIT = 10**8


def check(v):
    if not v:
        raise ValueError("matched table discrepancy")


def project(path):
    raw = []
    for name,h in SOURCES.items():
        b = (path/name).read_bytes()
        check(sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==h)
        raw.append(json.loads(b))
    run,bounds = raw
    check(run["namespace"]=="hepta-seven-f6484b50/matched-terminal-1")
    check(bounds["scale"]==10**12 and bounds["log_unit"]==UNIT)
    stages = []
    for x in run["prefixes"]:
        c = x["counts"]
        n = x["pairs"]
        check(c["complete_conditional_PMFs"]==8*n)
        check(c["parent_interval_full"]==c["parent_interval_hia"])
        check(c["interval_full"]==c["interval_hia"])
        check(c["parent_interval_full"]+c["interval_full"]==c["policy_callback_returns"])
        table = {}
        for law in LAWS:
            obj = x["cert"][law]
            check(obj["pairs"]==n and obj["native_calls"]==9*n)
            for group,(t,a,_) in GROUPS.items():
                g = obj["groups"][group]
                check(g["child"]==a*UNIT and -UNIT<=g["worst_parent"]<=t*UNIT)
                v = g["log_lower"]
                check(g["passed"]==(min(v)>=11*UNIT))
                table[group+"/"+law] = v
        stages.append(dict(pairs=n,passed=x["passed"],logs=table,parent=c["parent_interval_hia"],
                           proposed=c["interval_hia"],complete=c["complete_conditional_PMFs"]))
    return dict(commit=COMMIT,sources=SOURCES,stages=stages,expected=bounds["matched"])


def log_high(q):
    r = (q-1)/(q+1)
    check(abs(r)<1)
    s = sum(2*r**j/j for j in range(1,48,2))
    return s+max(F(0),2*r**49/(49*(1-r*r)))


def offset(n,m,mid,lo,hi):
    check(0<lo<=mid<=hi)
    lower_log,upper_log = log_high(F(lo,mid)),log_high(F(hi,mid))
    omega = (m-n*lower_log)/(upper_log-lower_log)
    check(0<=omega<=n and m>=11)
    room = m-11
    d = lo*room/(n-omega*(1-F(lo,hi))+room)
    check(0<=d<lo and d*((n-omega)/(lo-d)+omega/(hi-d))<=room)
    return d


def floors(g,n,logs):
    t,a,v = GROUPS[g]
    m,c,r = [F(x,UNIT) for x in logs]
    gain = offset(n,m,5,4-t,6+t)
    calls = offset(n,c,8,2,14)
    risk = offset(n,r,v,v-1-a-20*(t-a),v+19+20*t-a)
    j = gain+calls/100+risk/4
    span = t+1
    vals = [gain,risk,calls,j]
    slopes = [2*span,40*span,12,12*span+F(12,100)]
    return dict(floors=[int(z*10**12) for z in vals],
                tv=[int(z*10**12/s) for z,s in zip(vals,slopes)])


def verify(data):
    check(data["commit"]==COMMIT and data["sources"]==SOURCES)
    stages = data["stages"]
    check([r["pairs"] for r in stages]==[32768,65536,131072])
    names = {g+"/"+law for g in GROUPS for law in LAWS}
    minima = []
    for k,r in enumerate(stages):
        check(set(r["logs"])==names and r["complete"]==8*r["pairs"])
        z = [v for q in r["logs"].values() for v in q]
        check(len(z)==18 and all(type(a) is int for a in z))
        minima.append(min(z))
        check((min(z)>=11*UNIT)==r["passed"]==(k==2))
    last = stages[-1]
    grouped = {key:floors(key.split("/")[0],last["pairs"],values) for key,values in last["logs"].items()}
    smallest = [min(g["floors"][j] for g in grouped.values()) for j in range(4)]
    out = dict(pairs=last["pairs"],k=11,minima=minima,groups=grouped,minimum=smallest,
               all_component_tv=min(min(g["tv"][:3]) for g in grouped.values()),
               all_utility_tv=min(g["tv"][3] for g in grouped.values()))
    check(data["expected"]==out)
    return dict(hia_actions=last["parent"]+last["proposed"],floors=smallest,minima=minima,
                pmf=last["complete"],scale=10**12,log_scale=UNIT,groups=len(grouped))


if __name__=="__main__":
    obj = (project(Path(sys.argv[1])) if len(sys.argv)>1 else
           verify(json.loads((HERE/"matched_projection.json").read_bytes())))
    print(json.dumps(obj,sort_keys=True,separators=(",",":")))
