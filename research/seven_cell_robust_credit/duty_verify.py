"""Independent full-information verification of causal requests and optimal lower bounds."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from math import prod
import json
from pathlib import Path
import sys

from duty_min import brute,holds,optimum
from sense_prepare import HERE,check,digest,dump,pin,put
from sharp_precision import state
from sharp_review_check import independent,utility


def truth(arms,labels,pair,prior):
    tables,values = [],[]
    for items,ys in zip(arms,labels,strict=True):
        scores = [[utility(row[k],y) for k in pair] for row,y in zip(items,ys,strict=True)]
        tables.append(scores)
        values.append(F(sum(b-a for a,b in scores),len(items)))
    q,u,t,v = state(values[:6])
    path = [q,u,t,v]
    who = [1,q,u,1,t,v,v]
    history = prior["host"]
    observed = [history["rounds"][0][0],history["recovered"][0],
                history["rounds"][1][0],history["recovered"][1]]
    check(observed==path,"original deployment")
    first,box,bounds = [],[],[]
    for i,r in enumerate(who):
        seen = [p[r] for p in tables[i]]
        first.append([r,len(seen),sum(seen),pin(dump(seen))])
        if i>=5:
            continue
        intervals,net = [],[]
        for row,points in zip(arms[i],tables[i],strict=True):
            low,high = independent(row[pair[r]],row[pair[1-r]],points[r])
            check(low<=points[1-r]<=high,"realizable")
            sides = [[p,p] for p in points]
            sides[1-r] = [low,high]
            intervals.append(sides)
            a,b = sides
            net.append((b[0]-a[1],b[1]-a[0],points[1]-points[0]))
        box.append(intervals)
        bounds.append(net)
    cert = optimum(bounds,path)
    enumerated = brute(bounds,path,cert)
    return dict(path=path,first=first,tables=tables,box=box,bounds=bounds,
                minimum=sum(map(len,cert)),witness=cert,enumerated=enumerated)


def check_order(key,idx,r,record):
    check(record["path"]==r["path"] and record["first"]==r["first"],"oracle")
    q,u,t,v = r["path"]
    w,j = divmod(idx,6)
    first = r["first"]
    raw = r["tables"]
    intervals = r["box"]
    events,asks = [],[]
    selected = [set() for _ in range(5)]
    right,left = 2+q+u,5-q-u
    coefficients = [right+left,q*left+(2-q)*right,u*left+(1-u)*right,left+right]
    rules = {0:({0:1},1,q),3:(dict(enumerate(coefficients)),1,t)}
    if q:
        rules[1] = ({1:1},1,u)
    if t!=u:
        rules[4] = ({4:1},t,int(v!=u))
    for stage,(actor,n,_,seal) in enumerate(first):
        events.append([stage,actor,-1,seal])
        if stage not in rules:
            continue
        weights,which,expected = rules[stage]
        common = prod(len(raw[i]) for i in weights)
        while True:
            gaps = [F(0),F(0)]
            totals = [0]*4
            choices = []
            for i,m in weights.items():
                n = len(raw[i])
                for pos,sides in enumerate(intervals[i]):
                    alt = 1-first[i][0]
                    opened = pos in selected[i]
                    width = sides[alt][1]-sides[alt][0]
                    if not opened and width:
                        if key=="input":
                            order = 0
                        elif key=="width":
                            order = -F(m*width,n)
                        else:
                            data = "|".join(map(str,("h7-duty-v1",int(key),w,j,i,pos)))
                            order = int(sha256(data.encode()).hexdigest(),16)
                        choices.append((order,i,pos,alt))
                    for edge in (0,1):
                        a = raw[i][pos][which] if opened else sides[which][edge]
                        b = raw[i][pos][1-which] if opened else sides[1-which][1-edge]
                        gaps[edge] += F((a-b)*m,n)
                        totals[edge] += a*m*(common//n)
                        totals[3-edge] += b*m*(common//n)
            result = 1 if gaps[0]>0 else 0 if gaps[1]<=0 else 2
            events.append([stage,totals,result])
            if result!=2:
                check(result==expected,"unique decision")
                break
            _,i,pos,alt = min(choices)
            check(record["asks"][len(asks)]==[stage,i,pos],"question")
            asks.append([stage,i,pos])
            selected[i].add(pos)
            events.append([i,alt,pos,raw[i][pos][alt]])
    check(asks==record["asks"] and pin(dump(events))==record["events"],"complete event trace")
    check(holds(r["bounds"],r["path"],selected) and len(asks)>=r["minimum"],"sufficiency")
    return dict(total=len(asks),prior=sum(s>i for s,i,p in asks),late=sum(s==3 for s,i,p in asks),
                gates=sum(len(e)==3 for e in events))


def comp(data,oracle):
    count = sum(x["total"] for x in data)
    directions = [sum(r["total"] for r in data[i::6]) for i in range(6)]
    windows = [sum(r["total"] for r in data[i:i+6]) for i in range(0,48,6)]
    check(count==sum(directions)==sum(windows),"grouped charges")
    return dict(supplement=count,requests=count+336,prior=sum(x["prior"] for x in data),
                second_offer=sum(x["late"] for x in data),gates=sum(x["gates"] for x in data),
                paths_at_bound=sum(r["total"]==o["minimum"] for r,o in zip(data,oracle,strict=True)),
                max_path=max(r["total"] for r in data),directions=directions,windows=windows)


def verify(folder,logs,out):
    session = json.loads((HERE/"duty_live.json").read_bytes())
    note = json.loads((HERE/"sharp_feed.json").read_bytes())
    history = json.loads((HERE/"sharp_host_trace.json").read_bytes())["records"]
    check(digest(HERE/"sharp_host_trace.json")=="f53e3365be4d988076a13b5c4f0e8f14d20a53dd209f9da39f465678e1eeb7fe",
          "original")
    check(digest(folder/"arms")==note["proposals"] and digest(folder/"gold")==note["evaluation"],"trials")
    check(digest(HERE/"duty_live.py")==session["source"] and digest(HERE/"duty_score.py")==session["review"]
          and digest(HERE/"DUTY_PLAN.md")==session["plan"] and digest(HERE/"sharp_feed.json")==session["feed"],
          "fixed procedure")
    visible = json.loads((folder/"arms").read_bytes())
    labels = json.loads((folder/"gold").read_bytes())
    truth_rows = [truth(visible[i//6],labels[i//6],note["pairs"][i%6],history[i]) for i in range(48)]
    check(set(session["results"])=={"input","width",*map(str,range(32))},"experiment count")
    methods = {}
    data = []
    for key,expected in sorted(session["results"].items()):
        check(digest(logs/key)==expected,"log")
        records = json.loads((logs/key).read_bytes())
        checked = [check_order(key,i,r,x) for i,(r,x) in enumerate(zip(truth_rows,records,strict=True))]
        methods[key] = comp(checked,truth_rows)
        if key=="width":
            for i,(row,x) in enumerate(zip(truth_rows,records,strict=True)):
                data.append([i,row["path"],row["minimum"],row["witness"],x["asks"],x["events"]])
    put(out,dump(data))
    costs = [methods[str(i)]["supplement"] for i in range(32)]
    check(sum(d["gates"] for d in methods.values())==session["checks"]["decide"],"HIA count")
    return dict(code=digest(Path(__file__)),dp=digest(HERE/"duty_min.py"),cases=len(truth_rows),logs=len(methods),
                replay=digest(HERE/"duty_live.json"),evidence=digest(out),width=methods["width"],original=methods["input"],
                shuffled=dict(supplement=costs,total=sum(costs),lowest=min(costs),highest=max(costs)),
                minimum=sum(r["minimum"] for r in truth_rows),enumerated=sum(r["enumerated"] for r in truth_rows),
                by_direction=[sum(r["minimum"] for r in truth_rows[j::6]) for j in range(6)],
                path_counts=Counter("".join(map(str,r["path"])) for r in truth_rows))


if __name__=="__main__":
    print(json.dumps(verify(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
