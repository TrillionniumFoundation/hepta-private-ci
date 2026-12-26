"""After selection, integrate the two simulated actions and charge each logical peer exchange."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
import json

from . import train as t

r,x,check = t.r,t.x,t.check
N,P = r.N,r.P
EXPENSIVE = -F(47,2400)
PRIMARY = (r.SHUFFLE,r.LOCAL,r.STEP)+r.FIXED


def mean(rows):
    return sum(rows,F(0))/len(rows)


def gain(rate,size):
    check(0<=rate<=256 and 1<=size<=3)
    probability = F(rate,256)
    return ((1-probability)/3-F(47,6)*probability*F(1,4**size))/100


def outcomes(when,margin):
    check(type(when) is int and (when==0 or r.B<when<=N))
    if not when:
        return (F(0),)*4
    return (margin*(N-when),margin*2048,((31*margin+EXPENSIVE)/32)*(N-when),EXPENSIVE*(N-when))


def comparison(current,other,fee):
    check(len(current)==len(other) and len(current)%P==0)
    gap = [a-b for a,b in zip(current,other,strict=True)]
    panels = [mean(gap[start:start+P]) for start in range(0,len(gap),P)]
    delta = mean(gap)
    check(delta==mean(panels))
    return dict(delta=str(delta),better=sum(v>0 for v in gap),worse=sum(v<0 for v in gap),
                unchanged=sum(v==0 for v in gap),worst=str(min(gap)),best=str(max(gap)),
                panel_deltas=list(map(str,panels)),panels_up=sum(v>0 for v in panels),
                panels_down=sum(v<0 for v in panels),extra_bytes=fee,
                break_even=str(delta/fee) if fee>0 else None)


def traffic(name):
    if name in r.FIXED or name in (r.LOCAL,r.STEP):
        return dict(used=0,required=0,payload_all=0,messages_used=0)
    kind,num = name.split("_")
    peers = int(num)
    check(kind in r.ROUTES and peers in r.DEGREES)
    return dict(used=peers*r.BYTES,required=(P-1 if kind=="sorted" else peers)*r.BYTES,
                payload_all=(P-1)*r.BYTES,messages_used=peers)


def summarize(name,records,margins,rates):
    stops = [v for row in records for v in row["first"]]
    check(len(stops)==len(margins)==P*t.PANELS)
    all_steps = [sum(x) for x in zip(*(v["all_steps"] for v in records),strict=True)]
    after = [sum(x) for x in zip(*(v["first_after"] for v in records),strict=True)]
    check(sum(all_steps)==N*len(stops) and sum(after)==len(stops))
    saved = [N-v if v else 0 for v in stops]
    here,future,drift,extreme = map(list,zip(*(outcomes(n,g) for n,g in zip(stops,margins,strict=True)),strict=True))
    errors = [int(n>0 and g<=0) for n,g in zip(stops,margins,strict=True)]
    bands = []
    for start,end in t.INTERVALS:
        ids = [i for i,rate in enumerate(rates) if start<=rate<end]
        check(len(ids)==16*t.PANELS)
        bands.append(dict(range=[start,end],adopted=sum(stops[i]>0 for i in ids),
                          within=str(mean([here[i] for i in ids])),errors=sum(errors[i] for i in ids)))
    info = dict(users=len(stops),switched=sum(v>0 for v in stops),at_128=sum(0<v<=128 for v in stops),
                all_steps=all_steps,choices_after=after,within=str(mean(here)),per_step=str(mean(here)/N),
                remaining=sum(saved),errors=sum(errors),bands=bands,traffic_each=traffic(name),
                panels_with_error=sum(any(errors[i:i+P]) for i in range(0,len(errors),P)),
                above_zero=sum(v>0 for v in here),below_zero=sum(v<0 for v in here),worst=str(min(here)),
                future_2048=str(mean(future)),drift=str(mean(drift)),drift_loss=sum(v<0 for v in drift),
                extreme=str(mean(extreme)))
    return info,here


def summarize_class(trial,category,sessions,table):
    check(len(sessions)==t.PANELS)
    margins,base,rates = [],[],[]
    teacher = Counter()
    appearances = Counter()
    records = {k:[] for k in r.METHODS}
    for index,session in enumerate(sessions):
        devices,network,shuffle = t.design(trial,category,index)
        check(session["binding"]==t.binding(devices,network,shuffle))
        for rate,size in devices:
            scores = table(rate,size)
            check(scores[28]-scores[0]==gain(rate,size))
            margins.append(gain(rate,size))
            base.append(scores[0])
            rates.append(rate)
        teacher.update(session["bills"])
        appearances.update(dict(enumerate(session["teachers"])))
        for name,log in session["selected"]["records"].items():
            check(len(log["first"])==P)
            records[name].append(log)
            expected = traffic(name)
            if expected["used"]:
                billed = session["selected"]["exchange"][name]
                check(all(billed[key]==count*P for key,count in expected.items()))
    check(appearances.total()==N*len(margins))
    check(teacher["points"]==100*teacher["correct"]-2*teacher["reads"]-teacher["query"]-teacher["item"])
    reports,outcomes_by_name = {},{}
    for name,items in records.items():
        reports[name],outcomes_by_name[name] = summarize(name,items,margins,rates)
    def compare(a,b):
        fee = traffic(a)["required"]-traffic(b)["required"]
        return comparison(outcomes_by_name[a],outcomes_by_name[b],fee)
    primary = {key:compare(r.MAIN,key) for key in PRIMARY}
    for name,report in reports.items():
        report["vs_local"] = compare(name,r.LOCAL)
    strongest = max(r.FIXED,key=lambda name:F(reports[name]["within"]))
    passed = all(F(row["delta"])>0 for row in primary.values()) and reports[r.MAIN]["errors"]==0
    return dict(teacher=teacher, distinct_teachers=sum(v>0 for v in appearances.values()),
                original_events=appearances.total(),additional_calls=0,base=str(mean(base)),
                main=primary,best_fixed=strongest,passed=passed,methods=reports)


def run():
    raw = (t.HERE/"selection.json").read_bytes()
    selection = json.loads(raw)
    trial,seed = t.seed()
    check(selection["seed"]==seed and selection["files"]==t.identity())
    population = x.b.o.law.Population()
    @lru_cache(maxsize=None)
    def table(rate,size):
        return population.table(rate,size,F(0))
    data = {key:summarize_class(trial,key,selection["panels"][key],table) for key in t.CONDITIONS}
    check(selection["files"]==t.identity() and raw==(t.HERE/"selection.json").read_bytes())
    return dict(selection=x.digest(raw),classes=data,primary=data[t.COHERENT]["passed"])


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
