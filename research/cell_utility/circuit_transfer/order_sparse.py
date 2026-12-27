"""Sparse exceptions to a transition rule, selected only on disjoint development groups."""
from collections import Counter,defaultdict
from pathlib import Path
import sys

import order_repeat as r
from order_repeat import check,NAMES,steps,ask,remove,score
import order_telecom as tele
from order_public import classify
import order_coherent as opt
import teachers as t

LEVELS = (1,2,4,8,16,32,2**60)
ARM = ("default","pair","backoff","global","local","priced","choose")


def panels(folder,tel):
    for domain in ("airline","retail"):
        study = t.prepare(folder,domain)
        ids = sorted(t.prefix.ACTIONS[domain][1:])
        sets = {v:k for k,block in enumerate(study.blocks) for v in block}
        groups = [[[] for _ in range(4)] for _ in range(3)]
        for n,source in enumerate(NAMES):
            for ep in t.load(folder,domain,source)[1]:
                if ep["reward_info"]["reward"]!=1 or classify(ep)[0] not in ("eligible","repeated"):
                    continue
                fold = sets[t.prefix.task_root(domain,ep["task_id"])]
                seq = tuple(ids.index(c["name"]) for m in ep["messages"] if m["role"]=="assistant"
                            for c in m.get("tool_calls") or [])
                groups[fold][n].append(seq)
        for j,label in enumerate(NAMES):
            yield domain+"/"+label,*groups[:2],j,groups[2][j]
    units,examples,_ = tele.read(tel)
    for name in tele.td.TOPICS:
        study = tele.td.partition((units,None,None,None),name)
        groups = [[[s for u,s in rows if u in block] for rows in examples] for block in study.blocks]
        for j,label in enumerate(NAMES):
            yield name+"/"+label,*groups[:2],j,groups[2][j]


def unite(parts,h,omit=None):
    return [s for i,rows in enumerate(parts) if i!=h and i!=omit for s in rows]


def default(c,q,p):
    return r.choose(q,p,c,"transition")


def first(q,votes):
    return min(q,key=lambda a:(-votes[a],a))


def policy(c,development):
    exact = defaultdict(Counter)
    for (q,p,y),v in c.items():
        if isinstance(q,tuple) and p is not None:
            exact[q,p][y] += v
    base = {}
    counts = Counter()
    for (q,p),votes in exact.items():
        y = first(q,votes)
        if default(c,q,p)!=y:
            base[q,p] = (sum(votes.values()),y)
            counts[p] += 1
    def trim(t):
        return {key:y for key,(support,y) in base.items() if support>=t}

    def candidate(t):
        sub = trim(t)
        hits = sum(roll(ask(s),c,sub)==s for s in development)
        return hits,-len(sub),t

    chosen = max(map(candidate,LEVELS))
    routes = {"default":{},"global":trim(chosen[-1])}
    gates = {"global":chosen[-1]}
    diff = Counter()
    for s in development:
        for q,p,y in steps(s):
            if (q,p) in base:
                old = default(c,q,p)
                diff[q,p] += int(base[q,p][1]==y)-int(old==y)
    for mode,price in (("local",0),("priced",1)):
        cut = {}
        for prev in counts:
            keys = [key for key in base if key[1]==prev]
            def utility(threshold):
                use = [key for key in keys if base[key][0]>=threshold]
                return 100*sum(diff[key] for key in use)-price*len(use),-len(use),threshold
            cut[prev] = max(map(utility,LEVELS))[-1]
        routes[mode] = {key:y for key,(s,y) in base.items() if cut[key[1]]<=s}
        gates[mode] = Counter("off" if k==LEVELS[-1] else str(k) for k in cut.values())
    gates["global"] = "off" if chosen[-1]==LEVELS[-1] else str(chosen[-1])
    pair = sum(r.generate(ask(s),c,"pair")==s for s in development)
    plain = sum(roll(ask(s),c,{})==s for s in development)
    gates["choice"] = "pair" if pair>plain else "default"
    return routes,gates,len(base)


def roll(q,c,links):
    p = -1
    actions = []
    while q:
        if (q,p) in links:
            p = links[q,p]
        else:
            p = default(c,q,p)
        actions.append(p)
        q = remove(q,p)
    return tuple(actions)


def misses(test,c):
    by_layer = [[0]*6 for _ in range(5)]
    allowed1,allowed2 = [],[]
    for s in test:
        failure = False
        top,any_vote = True,True
        for q,p,a in steps(s):
            opts = sorted(set(q))
            votes = {k:c[q,p,k] for k in opts}
            if a!=default(c,q,p):
                top &= votes[a]>0 and first(q,votes)==a
                any_vote &= votes[a]>0
            if failure:
                continue
            for i,(g,h) in enumerate(((q,p),(q,None),(None,p),(None,None),(None,None))):
                scores = {k:c[g,h,k] for k in opts}
                if max(scores.values()) or i==4:
                    winner = first(q,scores)
                    break
            check(winner==r.choose(q,p,c,"conditional"))
            if winner!=a:
                failure = True
                z = by_layer[i]
                for j,v in enumerate((1,not votes[a],not scores[a],scores[a]==scores[winner],
                                      len(opts),not max(votes.values()))):
                    z[j] += v
        if top:
            allowed1.append(s)
        if any_vote:
            allowed2.append(s)
    return by_layer,[opt.fast(x,"conditional")[0] for x in (allowed1,allowed2,test)]


def trial(train,develop,h,test):
    bank,dev = unite(train,h),unite(develop,h)
    models = {i:r.fit(rows,("conditional","pair")) for i,rows in enumerate(train) if i!=h}
    total = sum(models.values(),Counter())
    check(total==r.fit(bank,("conditional","pair")))
    routes,gates,size = policy(total,dev)
    choices = {}
    traffic = {}
    for tag,links in routes.items():
        choices[tag] = [roll(ask(s),total,links) for s in test]
        traffic[tag] = [len(links),sum((q,p) in links for s in choices[tag] for q,p,y in steps(s))]
    choices["pair"] = [r.generate(ask(s),total,"pair") for s in test]
    choices["backoff"] = [r.generate(ask(s),total,"conditional") for s in test]
    choices["choose"] = choices[gates["choice"]]
    data = {tag:score(test,choices[tag],set())["all"] for tag in ARM}
    info,upper = misses(test,total)
    check(sum(x[0] for x in info)==len(test)-data["backoff"][1])
    check(data["default"][1]<=upper[0]<=upper[1]<=upper[2]<=len(test))
    check(max(data[k][1] for k in routes)<=upper[0])
    changes = {}
    for i,part in models.items():
        removed = total.copy()
        removed.subtract(part)
        rebuilt = r.fit(unite(train,h,i),("conditional","pair"))
        check(+removed==rebuilt)
        val = unite(develop,h,i)
        ra = policy(+removed,val)
        rb = policy(rebuilt,val)
        check(ra==rb)
        changes[str(i)] = {k:len(set(ra[0][k].items())^set(v.items())) for k,v in routes.items()}
    return dict(measures=data,traffic=traffic,upper=upper,miss=info,train=len(bank),dev=len(dev),
                candidates=size,gates=gates,withdraw=changes)


def summarize(folds):
    overall = {}
    for name in ("airline","retail",*tele.td.TOPICS,"combined"):
        vals = [v for k,v in folds.items() if name=="combined" or k.split("/")[0]==name]
        add = tele.reduce_rows
        solved = {k:add(v["measures"][k] for v in vals) for k in ARM}
        counts = {k:add(v["traffic"][k] for v in vals) for k in vals[0]["traffic"]}
        errors = [add(v["miss"][j] for v in vals) for j in range(5)]
        overall[name] = dict(solved=solved,traffic=counts,upper=add(v["upper"] for v in vals),
                             missed=errors,training=sum(v["train"] for v in vals),
                             dev=sum(v["dev"] for v in vals),candidates=sum(v["candidates"] for v in vals))
    return overall


def report(folder,tel):
    folds = {name:trial(train,dev,h,test) for name,train,dev,h,test in panels(folder,tel)}
    check(len(folds)==20)
    return dict(folds=folds,summary=summarize(folds),qualified=False)


if __name__=="__main__":
    print(tele.wire(report(*map(Path,sys.argv[1:]))),end="")
