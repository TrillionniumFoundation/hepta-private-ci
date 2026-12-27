"""Reconstruct training, HIA decisions, daily debits and both selectors via direct arithmetic."""
from collections import Counter, defaultdict
from datetime import timedelta
from fractions import Fraction
import json
from pathlib import Path
import sys

from deferred_check import wire
from fremont_reference import recorded
from hour_review import grid,keys,names,ORDER
from scale_audit import check
from settle_split_check import digest


def lower(x):
    return sorted(x)[(len(x)-1)//2]


def example(data,cut):
    # Independent calendar lookup at each of the 28 lags.
    ranks = {s:d for day in keys(data) for s,d,err in day}
    result = []
    for time,(g,(s,x,y)) in sorted(data.items()):
        past = [time-timedelta(days=i+1) for i in range(28)]
        known = [data[t][1][1] for t in past if t in data and data[t][0]==g]
        size = len(known)
        r = ranks[s]["A16"]
        med = 4096*abs(x-lower(known or [x]))
        tests = (g>=4,time.hour>11,7<=time.hour<=9 or 16<=time.hour<=18,
                 x>cut,sum(known)>x*size,1024*(x+20)<r,size<=7,
                 max(known or [x])-min(known or [x])>x+20,r>81920,time.weekday() in (0,4))
        result.append((s,x,abs(y-x),r,med,tests,g,ranks[s]))
    return result


def location(program,conditions):
    i = 0
    rule = 0
    for pos,f,no,yes in program:
        if pos==i:
            rule = yes if conditions[f] else no
            if conditions[f]:
                i += 1
        elif pos<i:
            i += 1
    return i,rule


def learned(program,train,test):
    aggregates = [[0]*6 for _ in range(len(program)+1)]
    for s,x,err,r,m,mask,g,labels in train:
        i,_ = location(program,mask)
        d = err*4096
        aggregates[i] = [u+v for u,v in zip(aggregates[i],(1,r,d,r*r,d*d,r*d),strict=True)]
    result = []
    limit = 4096*10**6
    for s,x,err,r,m,mask,g,labels in test:
        i,k = location(program,mask)
        n,y,d = aggregates[i][:3]
        if k in (1,2,5):
            a = 32 if k==1 else 256
            r = min(limit,max(0,r+(d-y)//(n+a)))
        if k in (3,4,5):
            r = min(limit,r+m//(4 if k==4 else 8))
        result.append(r)
    return result,aggregates


def choose(days,points,quota):
    selected = []
    for batch,take in zip(days,quota,strict=True):
        selected.extend(sorted(sorted(batch,key=lambda i:(-points[i],i))[:take]))
    return selected


def settle(rows,ids):
    y = [r[2] for r in rows]
    cost = sum(y)+20*len(ids)-sum(y[i] for i in ids)
    hit = sum(d<=20 for d in y)+sum(2*int(y[i]>20)-1 for i in ids)
    return [hit,cost,len(ids),digest(wire(ids))]

def replay_choice(result,table,span):
    first,second = span
    def cost(j,k):
        return table[k][j][1]
    seq = iter(result["sequence"])
    def visit(j,allowed):
        t,ids,vals = next(seq)
        check(t==j and sorted(ids)==allowed and vals==[cost(j,k) for k in ids])
        return sum(vals)
    valid = [visit(0,second)]
    order = [0]
    for j,(base,new) in enumerate(result["moves"],1):
        check(j==new and base in order)
        prev = visit(base,first)
        if visit(j,first)<prev:
            order.append(j)
            valid.append(visit(j,second))
    check(next(seq,None) is None and len(result["moves"])==5)
    check(result["calls"]==10*len(first)+len(order)*len(second))
    check(result["accepted"]==order and result["E"]==order[valid.index(min(valid))])
    leader,maximum = 0,Fraction(0)
    for j in order:
        gain = {k:cost(0,k)-cost(j,k) for k in table}
        net = sum(Fraction(gain[k],max(cost(0,k),1)) for k in table)
        win = sum(d>0 for d in gain.values())
        hits = sum(v[j][0]-v[0][0] for v in table.values())
        periods = [sum(gain[k] for k in group) for group in span]
        passes = (j==0 or (hits>=0 and win*2>=len(table) and all(d>0 for d in periods) and net>0))
        check(result["checks"][str(j)]==[periods,hits,win,str(net),passes])
        if passes and net>maximum:
            leader,maximum = j,net
    check(leader==result["H"])
    return result["calls"]


def countable(routing,weights,rows,stats,record):
    # The external model is fitted independently on both machines. Here replay the final
    # actions from the recorded indices and audit the surrounding roster and controls.
    days = defaultdict(list)
    for i,row in enumerate(rows):
        days[row[0][:10]].append(i)
    ndays = [days[d] for d in sorted(days)]
    quota = [len(g)//4 for g in ndays]
    actions = {}
    for k in ORDER:
        actions[k] = choose(ndays,[r[-1][k] for r in rows],quota)
    for mode,fac in (("M8",8),("M4",4)):
        actions[mode] = choose(ndays,[min(4096000000,r[3]+r[4]//fac) for r in rows],quota)
    flags = routing["flags"]
    old = [i for i,r in enumerate(rows) if flags[r[6]]]
    actions["old"] = old
    cap = len(old)
    nr = len(rows)
    grant = [sum((j+1)*cap//nr-j*cap//nr for j in day) for day in ndays]
    for label in ("X","A16"):
        actions["same_"+label] = choose(ndays,[r[-1][label] for r in rows],grant)
    for tag,prog in weights.items():
        keys,stat = learned(prog,stats,rows)
        actions[tag] = choose(ndays,keys,quota)
    check(record["caps"]==dict(quarter=quota,same=grant))
    check(set(record["plans"])==set(actions)|{"boost"})
    for tag,ids in actions.items():
        check(record["plans"][tag]==ids)
    ext = record["plans"]["boost"]
    check(ext==sorted(set(ext)) and set(ext)<=set(range(nr)))
    counts = Counter(rows[k][0][:10] for k in ext)
    check([counts[d] for d in sorted(days)]==quota)
    plans = {tag:settle(rows,ids) for tag,ids in record["plans"].items()}
    for k,label in routing["choice"].items():
        plans["E_"+k] = plans[label]
    return plans,len(actions)

def check_block(index,inputs,chapter,local):
    known = recorded("hour_ab_source.json")
    ref = recorded(f"hour_c{index}_source.json")
    lock = recorded(f"grow_stage{index}.json")
    result = recorded(f"grow_release{index}.json")
    check(result["index"]==lock["index"]==index and digest(wire(lock))==result["stage"])
    archive = (local/"actions.json").read_bytes()
    check(digest(archive)==result["actions"])
    actions = json.loads(archive)
    paths = ("H","E","B")
    weights = {s:lock["programs"][s] for s in ["parent","local_E"]}
    models = {}
    for line in paths:
        for j,v in enumerate(lock["paths"][line]["candidates"]):
            weights[line+str(j)] = v["program"]
            models[line+str(j)] = {}
    missing = dict(lock["missing"])
    refs,truth = {},{}
    checks = Counter()
    for k in names(index):
        service,parts = grid(chapter,ref,k,"C")
        if not all(parts):
            missing.setdefault(k,[]).append("C")
        if k not in lock["prior"]:
            continue
        actual,_ = grid(inputs,known,k,"B")
        threshold = lower([x for g,(s,x,y) in actual.values() if x>0] or [0])
        check(lock["calibration"][k][0]==threshold)
        training = example(actual,threshold)
        for name in models:
            _,models[name][k] = learned(weights[name],training,[])
        if k in missing:
            continue
        rows = example(service,threshold)
        refs[k] = [[r[0],r[1]] for r in rows]
        truth[k] = [r[2] for r in rows]
        order = actions["orders"][k]
        scores,m = countable(lock["prior"][k],weights,rows,training,order)
        official = result["records"][k]
        check(scores==official["scores"] and len(rows)==official["hours"])
        check(digest(wire(order["caps"]))==official["caps"] and order["boost"]==official["teacher"])
        for method,value in official["changes"].items():
            check(len(set(order["plans"]["H0"])^set(order["plans"][method]))==value)
        checks.update(dict(stations=1,hours=len(rows),direct_actions=m,boost_settlements=1))
    for line in paths:
        for j,v in enumerate(lock["paths"][line]["candidates"]):
            check(digest(wire(models[line+str(j)]))==v["fits"])
    check(result["missing"]==missing)
    check(set(result["records"])==set(refs)==set(actions["orders"]))
    public = digest(wire(dict(index=index,requests=refs)))
    check(public==result["roster"]==actions["requests"])
    check(digest(wire(dict(index=index,roster=public,missing=missing,answer=truth)))==result["answers"])
    if index<5:
        years = [sorted(k for k in refs if k.endswith(str(2016+2*index+j))) for j in range(2)]
        for line in paths:
            table = {k:[r["scores"][line+str(i)][:3] for i in range(6)] for k,r in result["records"].items()}
            checks["calls"] += replay_choice(result["selection"][line],table,years)
    else:
        check(not result["selection"])
    return dict(index=index,verified=checks,result=digest(wire(result)),actions=result["actions"])


if __name__=="__main__":
    print(json.dumps(check_block(int(sys.argv[1]),*map(Path,sys.argv[2:])),sort_keys=True,indent=2))
