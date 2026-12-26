"""Evaluate policies only after their choices have been committed. All paired gaps refer to the same events."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
import json

from . import train as t

m,p,x,check = t.m,t.p,t.x,t.check
old,r = m.old,m.r
N,P = m.N,m.P


def bytes_sent(method):
    check(method in p.ALL)
    if method=="random_15":
        return 15*r.BYTES
    if method in ("sorted_15","pooled_47","learned","protected","reject","local","main"):
        return 47*r.BYTES
    return 0


def group(values,gate):
    check(len(values)==len(gate))
    def avg(q):
        return str(old.mean(q)) if q else None
    accepted = [v for v,a in zip(values,gate,strict=True) if a]
    declined = [v for v,a in zip(values,gate,strict=True) if not a]
    return dict(yes=avg(accepted),no=avg(declined))


def score(method,stops,margins,gate):
    n = P*t.PANELS
    check(len(stops)==len(margins)==len(gate)==n)
    current,future,drift,extreme = map(list,zip(*(old.outcomes(idx,g) for idx,g in zip(stops,margins,strict=True)),strict=True))
    erroneous = [int(i>0 and g<=0) for i,g in zip(stops,margins,strict=True)]
    summary = dict(users=n,switched=sum(v>0 for v in stops),at_128=sum(0<v<=128 for v in stops),
                   errors=sum(erroneous),error_panels=sum(any(erroneous[i:i+P]) for i in range(0,n,P)),
                   within=str(old.mean(current)),per_event=str(old.mean(current)/N),future_2048=str(old.mean(future)),
                   drift=str(old.mean(drift)),drift_loss=sum(v<0 for v in drift),extreme=str(old.mean(extreme)),
                   positive=sum(v>0 for v in current),negative=sum(v<0 for v in current),
                   minimum=str(min(current)),conditional=group(current,gate),bytes_each=bytes_sent(method))
    return summary,current


def evaluate(trial,name,panels,table):
    check(len(panels)==t.PANELS)
    base,margins,gate = [],[],[]
    teacher = Counter()
    tracks = {method:[] for method in p.ALL}
    events = packets = payload = 0
    for index,session in enumerate(panels):
        devices,order = t.setup(trial,name,index)
        check(session["binding"]==t.digest(devices,order))
        outcome = session["selected"]
        check(outcome["packets"]==P*(P-1) and outcome["payload"]==P*(P-1)*r.BYTES)
        check(len(outcome["gate"])==P and all(type(x)==bool for x in outcome["gate"]))
        gate.extend(outcome["gate"])
        for rate,size in devices:
            scores = table(rate,size)
            check(scores[28]-scores[0]==old.gain(rate,size))
            margins.append(scores[28]-scores[0])
            base.append(scores[0])
        teacher.update(session["cost"])
        check(sum(session["teachers"])==N*P)
        events += N*P
        packets += outcome["packets"]
        payload += outcome["payload"]
        for key,row in outcome["records"].items():
            check(len(row["first"])==P)
            tracks[key].extend(row["first"])
    teacher["points"] = 100*teacher["correct"]-2*teacher["reads"]-teacher["color"]-teacher["joint"]
    info,values = {},{}
    for key,stops in tracks.items():
        info[key],values[key] = score(key,stops,margins,gate)
    best = max(r.FIXED,key=lambda key:F(info[key]["within"]))
    comparisons = {}
    for key in p.ALL:
        if key==p.MAIN:
            continue
        result = old.comparison(values[p.MAIN],values[key],bytes_sent(p.MAIN)-bytes_sent(key))
        gaps = [a-b for a,b in zip(values[p.MAIN],values[key],strict=True)]
        result["conditional"] = group(gaps,gate)
        comparisons[key] = result
    check(all(g or tracks[p.MAIN][j]==tracks["fixed_244"][j] for j,g in enumerate(gate)))
    passed = all(F(comparisons[key]["delta"])>0 for key in p.PRIMARY) and info[p.MAIN]["errors"]==0
    return dict(methods=info,vs=comparisons,best_fixed=best,passed=passed,admitted=sum(gate),
                packets=packets,payload=payload,teacher=teacher,events=events,base=str(old.mean(base)),extra_calls=0)


def run():
    raw = (t.HERE/"selection.json").read_bytes()
    selected = json.loads(raw)
    trial,seed = t.seed()
    check(seed==selected["seed"] and t.identity()==selected["files"])
    population = x.b.o.law.Population()
    @lru_cache(maxsize=None)
    def table(rate,size):
        return population.table(rate,size,F(0))
    result = {key:evaluate(trial,key,selected["panels"][key],table) for key in t.CONDITIONS}
    check(t.identity()==selected["files"] and (t.HERE/"selection.json").read_bytes()==raw)
    return dict(selection=x.digest(raw),classes=result,primary=result[t.HIDDEN]["passed"])


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
