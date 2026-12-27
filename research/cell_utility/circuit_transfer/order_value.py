"""Full-denominator stopping: choose before observing a terminal or next action."""
from collections import defaultdict
from pathlib import Path
import json
import sys

import order_take as t

u,check = t.u,t.check
DEPTHS = t.DEPTHS
ARMS = ("local","shared")
RULES = ("watch","first","delayed")+tuple(k+str(d) for k in ("raw","gated") for d in DEPTHS)


def propose(model,cue,prefix):
    y,p,_ = model(cue,prefix)
    # Only the model and the observations so far enter this test.
    return y,bool(y) and p*len(y)>2*(1-p)


def prepare(model,cue,y,nodes):
    actions = []
    for d in DEPTHS:
        prefix = y[:d]
        node = nodes.setdefault((cue,prefix),len(nodes))
        pred,gate = propose(model,cue,prefix)
        hit = bool(pred) and pred==y[d:]
        actions.append([node,len(pred or ()),int(gate),int(hit)])
        if d==len(y):
            break
    return actions


def utility(item):
    _,size,_,ok = item
    return size if ok else -2 if size else 0


def choose(rows,k):
    if k=="watch":
        return None
    for d,(_,size,gate,_) in enumerate(rows):
        if size and (k=="raw"+str(d) or gate and k in ("first","gated"+str(d))):
            return d
    return None


def score(length,rows,k):
    d = choose(rows,k)
    v = [1,length,0,0,0,0,0,0,0,0]+[0]*10
    if d is not None:
        _,size,_,hit = rows[d]
        value = utility(rows[d])
        v[2:10] = [1,hit,1-hit,size*hit,value,d,int(d==length),size]
        v[10+d] = 1
        v[15+d] = value
    return v


def oracle(samples):
    # Retrospective only. One node per (batch, recipient, cue, observed prefix).
    groups = defaultdict(list)
    for row in samples:
        groups[row[0][0]].append(row)
    def visit(rows,d):
        check(len({tuple(row[d][:3]) for row in rows})==1)
        stop = sum(utility(row[d]) for row in rows)
        kids = defaultdict(list)
        for row in rows:
            if d+1<len(row):
                kids[row[d+1][0]].append(row)
        wait = sum(visit(part,d+1) for part in kids.values())
        return max(stop,wait)
    tree = sum(visit(rows,0) for rows in groups.values())
    perfect = sum(max(0,max(map(utility,row))) for row in samples)
    check(0<=tree<=perfect)
    return [tree,perfect]


def empty():
    return {g:{k:[0]*(2 if k=="limit" else 20) for k in (*RULES,"limit")} for g in t.b.GROUPS}


def groups(kind):
    return ("all","unseen" if kind==2 else "known","first" if kind else "repeat")


def best(scores):
    i = max(DEPTHS,key=lambda d:scores[d])
    return "raw"+str(i) if scores[i]>0 else "watch"


def generate(rows,split):
    test = [v for v in rows if v.group in split[2]]
    batches = {}
    for h,name in enumerate(u.NAMES):
        train = [v for v in rows if v.owner!=h and v.group in split[0]]
        for tick in sorted({v.number for v in test if v.owner==h}):
            past = [v for v in test if v.number<tick]
            own = [v for v in past if v.owner==h]
            known,personal = {v.group for v in past},{v.group for v in own}
            models = [t.fit(train+own),t.fit(train+past)]
            nodes,events = {},[]
            for v in test:
                if v.number!=tick or v.owner!=h:
                    continue
                kind = int(v.group not in personal)+int(v.group not in known)
                arms = [prepare(m,v.cues,v.target,nodes) for m in models]
                events.append([kind,len(v.target),*arms])
            batches[tick,name] = events
    return batches


def evaluate(batches):
    by_arm = {}
    for col,arm in enumerate(ARMS,2):
        values = [0]*5
        total = empty()
        choices = {}
        for tick in sorted({k[0] for k in batches}):
            current = best(values)
            choices[str(tick)] = current
            for (day,_),events in batches.items():
                if day!=tick:
                    continue
                panel = defaultdict(list)
                for item in events:
                    label,length = item[:2]
                    rows = item[col]
                    for g in groups(label):
                        panel[g].append(rows)
                    for k in RULES:
                        vec = score(length,rows,current if k=="delayed" else k)
                        for g in groups(label):
                            t.b.plus(total[g],k,vec)
                for g,samples in panel.items():
                    t.b.plus(total[g],"limit",oracle(samples))
            values = [total["all"]["raw"+str(i)][6] for i in DEPTHS]
        by_arm[arm] = dict(groups=total,choices=choices)
    return by_arm


def combine(items):
    result = {a:empty() for a in ARMS}
    for domain in items:
        for a,data in domain.items():
            for g,methods in data["groups"].items():
                for k,row in methods.items():
                    t.b.plus(result[a][g],k,row)
    return result


def measure(archive,tele):
    past = json.loads((u.HERE/"order_take.json").read_bytes())["summary"]
    data,events = {},{}
    for domain,rows,split in u.recordset(archive,tele):
        batches = generate(rows,split)
        data[domain] = evaluate(batches)
        events[domain] = [[d,n,z] for (d,n),z in sorted(batches.items())]
    full = combine(data.values())
    for arm,v in full.items():
        for g,table in v.items():
            for d in DEPTHS:
                raw = table["raw"+str(d)]
                ref = past[g][str(d)][arm]
                check(raw[3]==ref[4] and raw[2]-raw[8]==ref[0]-ref[8]-ref[9])
            for k in RULES:
                x = table[k]
                check(x[6]==x[5]-2*x[4]==sum(x[15:]) and x[2]==sum(x[10:15]))
                check(x[6]<=table["limit"][0]<=table["limit"][1]<=x[1])
    value = lambda arm:full[arm]["unseen"]["first"][6]
    ok = value("shared")>max(0,value("local"))
    return dict(domains=data,summary=full,passed=ok,live=False),events


def report(archive,tele):
    return measure(archive,tele)[0]


if __name__=="__main__":
    print(u.tc.wire(measure(*map(Path,sys.argv[1:3]))[int(sys.argv[3:]==["events"])]),end="")
