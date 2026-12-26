"""Verify the complete limited-memory traces against independent set enumeration and rational scores."""
from collections import Counter
from fractions import Fraction as F
from itertools import combinations
import json
from math import prod
from pathlib import Path
import sys

from duty_verify import truth
from sense_prepare import HERE,check,digest,dump,pin,put


def best(old,new,need,capacity):
    # With foreknowledge, any fixed number of old questions is most useful at highest gain.
    remaining = max(0,len(old)-capacity)
    old = sorted(old,reverse=True)
    need -= sum(old[:remaining])
    if need<=0:
        return remaining
    for j,value in enumerate(sorted(old[remaining:]+new,reverse=True),remaining+1):
        need -= value
        if need<=0:
            return j
    raise ValueError("impossible proof")


def bound(oracle,scored,limit):
    # Freeze the two early decisions and their original queries.
    q,_,t,_ = oracle["path"]
    entries = oracle["bounds"]
    common = prod(map(len,entries[:4]))
    total = 0
    old,new = [],[]
    for i,c in enumerate([7,4+3*q,2+q,7]):
        weight = c*(common//len(entries[i]))
        for j,(lo,hi,value) in enumerate(entries[i]):
            if lo==hi or (i,j) in scored:
                total += weight*(value if t else -value)
            else:
                total += weight*(lo if t else -hi)
                gain = weight*(value-lo if t else hi-value)
                (old if i<3 else new).append(gain)
    need = t-total
    optimum = best(old,new,need,limit)
    small = len(old)+len(new)<=13
    if small:
        gains = old+new
        for n in range(optimum+1):
            found = any(sum(x<len(old) for x in xs)>=len(old)-limit and sum(gains[x] for x in xs)>=need
                        for xs in combinations(range(len(gains)),n))
            check(found==(n==optimum),"exhaustive lower bound")
    return optimum,small


def replay(o,log,method,limit,strict):
    q,u,t,v = o["path"]
    declared = log["path"]
    complete = declared[2] is not None
    check(declared==(o["path"] if complete else [q,u,None,None]) and (complete or not strict),"action")
    seen,active = set(),set()
    asks,carry,events = [],[],[]
    items = o["box"]
    answers = o["tables"]
    scales = (7,7 if q else 4,2+q,7,1)
    early = None

    def span(k):
        i,j = k
        a,b,_ = o["bounds"][i][j]
        return F(scales[i]*(b-a),len(items[i]))

    def buy(k,tag):
        i,j = k
        check(k not in seen and k in active and i<=stage,"lookup rights")
        y = answers[i][j][1-o["first"][i][0]]
        active.remove(k)
        seen.add(k)
        asks.append([stage,i,j,tag])
        events.append(["read",stage,i,j,tag,y])

    for stage in range(7 if complete else 4):
        role,n,_,seal = o["first"][stage]
        events.append(["start",stage,role,seal])
        if stage<5:
            active.update((stage,j) for j,(lo,hi,_) in enumerate(o["bounds"][stage]) if lo<hi)
        if stage==0 or (stage==1 and q) or stage==3 or (stage==4 and t!=u):
            which = t if stage==4 else 1
            counted = range(4) if stage==3 else [stage]
            common = prod(len(items[i]) for i in counted)
            while True:
                totals = [F(0)]*4
                for i in counted:
                    factor = F(scales[i] if stage==3 else 1,len(items[i]))
                    for j,sides in enumerate(items[i]):
                        for r,a in enumerate([which,1-which]):
                            for b in (0,1):
                                val = answers[i][j][a] if (i,j) in seen else sides[a][b]
                                totals[2*r+b] += factor*val
                decision = 1 if totals[0]>totals[3] else 0 if totals[1]<=totals[2] else 2
                amounts = [z*common for z in totals]
                check(all(a.denominator==1 for a in amounts),"scale")
                events.append(["test",stage,list(map(int,amounts)),decision])
                if decision!=2:
                    check(decision==[q,u,0,t,int(v!=u)][stage] and (stage!=3 or complete),"exact direction")
                    break
                valid = [k for k in active if k[0] in counted]
                if not valid:
                    check(not complete and not strict and stage==3,"blocked")
                    break
                buy(min(valid,key=lambda k:(-span(k),k)),"decide")
        if stage<3:
            if method in ("old","recent"):
                kept = sorted(active,reverse=method=="recent")[:limit]
            else:
                order = 1 if method=="narrow" else -1
                kept = sorted(active,key=lambda k:(order*span(k),k))[:limit]
            if strict:
                for k in sorted(active-set(kept)):
                    buy(k,"prepay")
            active = set(kept)
            carry.append([list(k) for k in sorted(active)])
            if stage==2:
                early = {(i,j) for s,i,j,tag in asks if tag=="decide"}
        else:
            active.clear()
        events.append(["carry",stage,sorted(active)])
    check(asks==log["reads"] and carry==log["kept"] and pin(dump(events))==log["log"],"transcript")
    metrics = dict(completed=int(complete),asks=len(asks),early=len(early),
                   deferred=sum(s==3 and i<3 for s,i,j,k in asks),
                   prepay=sum(k=="prepay" for s,i,j,k in asks),
                   fresh=sum(s==3 and i==3 for s,i,j,k in asks),
                   final=sum(s==4 for s,i,j,k in asks),retained=sum(map(len,carry)))
    check(sum(metrics[k] for k in ["early","prepay","deferred","fresh","final"])==len(asks),"account")
    if strict:
        n,small = bound(o,early,limit)
        lower = n+len(early)+metrics["final"]
        check(lower<=len(asks) and lower>=o["minimum"],"cost")
        metrics.update(bound=lower,tight=int(lower==len(asks)),brute=int(small))
    return metrics


def run(folder,log,out):
    note = json.loads((HERE/"sharp_feed.json").read_bytes())
    old = json.loads((HERE/"sharp_host_trace.json").read_bytes())["records"]
    check(digest(HERE/"sharp_host_trace.json")=="f53e3365be4d988076a13b5c4f0e8f14d20a53dd209f9da39f465678e1eeb7fe","host")
    record = json.loads((HERE/"recall_live.json").read_bytes())
    check(digest(log)==record["log"] and digest(HERE/"RECALL_PLAN.md")==record["plan"],"trace")
    check(all(digest(HERE/k)==v for k,v in record["sources"].items()),"code")
    check(digest(folder/"arms")==note["proposals"] and digest(folder/"gold")==note["evaluation"],"input")
    arms = json.loads((folder/"arms").read_bytes())
    y = json.loads((folder/"gold").read_bytes())
    info = [truth(arms[i//6],y[i//6],note["pairs"][i%6],old[i]) for i in range(48)]
    sessions = json.loads(log.read_bytes())
    rows,aggregate = {},{}
    for k in (0,1,2,4,8,16,32,384):
        for policy in ("wide","old","recent","narrow"):
            for flag in (0,1):
                name = f"{k}_{policy}_{flag}"
                details = [replay(o,r,policy,k,flag) for o,r in zip(info,sessions[name],strict=True)]
                fields = sorted(details[0])
                rows[name] = [[d[f] for f in fields] for d in details]
                metrics = {f:sum(d[f] for d in details) for f in fields}
                metrics["windows"] = [sum(d["asks"] for d in details[i:i+6]) for i in range(0,48,6)]
                metrics["lost"] = [i for i,d in enumerate(details) if not d["completed"]]
                if k==384:
                    check(metrics["asks"]==141 and metrics["completed"]==48 and metrics["deferred"]==54,"full")
                aggregate[name] = metrics
                if k==0 and policy=="wide":
                    rows["columns_"+str(flag)] = fields
    check(len(sessions)==len(aggregate)==64 and sum(d["asks"] for d in aggregate.values())==record["requests"]["read"]
          and sum(d["completed"] for d in aggregate.values())==record["requests"]["end"],"totals")
    ref = aggregate["4_recent_1"]
    arm = aggregate["4_narrow_1"]
    gaps = [x-y for x,y in zip(arm["windows"],ref["windows"],strict=True)]
    put(out,dump(rows))
    return dict(verify=digest(Path(__file__)),input=digest(HERE/"recall_live.json"),rows=digest(out),
                main_gaps=gaps,pass_main=sum(gaps)<0 and max(gaps)<=0,results=aggregate)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
