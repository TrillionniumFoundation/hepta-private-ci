"""Forward-only cross-task and repeat-task feedback on public simulations."""
from collections import Counter,defaultdict
from pathlib import Path
import json
import sys

import order_path as p

s,u,check = p.s,p.s.u,p.check
ARM = (4,1,1)
KINDS = ("frozen","all","other","same")
NAMES = tuple(model+"/"+v for model in ("cue","path") for v in KINDS)+("identity",)


def empty():
    return {name:[0]*10 for name in NAMES}


def add(rows):
    rows = list(rows)
    return {name:u.tc.reduce_rows(x[name] for x in rows) for name in NAMES} if rows else empty()


def fit(rows):
    return Counter((r.cues,r.target) for r in rows),s.fit(rows,False)


def plus(a,b):
    return (a[0]+b[0],a[1]+b[1])


def minus(a,b):
    check(all(y<=x for x,y in zip(a,b)))
    return (a[0]-b[0],a[1]-b[1])


def make(data):
    seq,trans = data
    cue = defaultdict(Counter)
    overall = Counter()
    for (q,y),v in seq.items():
        cue[q][y] += v
        overall[y] += v
    lookup = p.edges(trans)
    cache = {}
    def predict(q):
        if q not in cache:
            z,done,_,_ = p.solve(lookup,q,ARM,None)
            cache[q] = ((u.most(cue.get(q) or overall),True),(z,done))
        return cache[q]
    return predict


def evaluate(r,options):
    predicted = {m+"/"+kind:answer[i] for i,m in enumerate(("cue","path"))
                 for kind,answer in options.items() if kind!="identity"}
    predicted["identity"] = options["identity"]
    out = empty()
    for name,(seq,ok) in predicted.items():
        y = r.target
        hit = u.hits(y,seq)
        ref,ended = predicted["path/frozen" if name.startswith("path/") else "cue/frozen"]
        exact = bool(ok and y==seq)
        baseline = bool(ended and y==ref)
        out[name] = [1,int(exact),int(ok and hit[2]),*hit[3:7],int(ok),
                     int(exact and not baseline),int(baseline and not exact)]
    return out


def replay(train,test):
    base = fit(train)
    cold = make(base)
    past = []
    batches = defaultdict(list)
    for r in test:
        batches[r.number].append(r)
    rounds = {}
    for number,batch in sorted(batches.items()):
        groups = defaultdict(list)
        for r in past:
            check(r.number<number)
            groups[r.group].append(r)
        prior = fit(past)
        full = plus(base,prior)
        check(full==fit(train+past))
        combined = make(full)
        patch = {}
        panels = {"new":[],"repeat":[]}
        for r in batch:
            history = groups.get(r.group,[])
            models = dict(frozen=cold,all=combined)
            if history:
                if r.group not in patch:
                    own = fit(history)
                    rest = minus(prior,own)
                    check(rest==fit([x for x in past if x.group!=r.group]))
                    check(minus(full,own)==plus(base,rest))
                    patch[r.group] = (make(plus(base,rest)),make(plus(base,own)),
                                      u.most(Counter(x.target for x in history)))
                models["other"],models["same"],personal = patch[r.group]
            else:
                models.update(other=combined,same=cold)
                personal = cold(r.cues)[0][0]
            answers = {k:f(r.cues) for k,f in models.items()}
            answers["identity"] = (personal,True)
            panels["repeat" if history else "new"].append(evaluate(r,answers))
        rounds[str(number)] = {k:add(v) for k,v in panels.items()}
        past.extend(batch)
    return rounds


def combine(rows):
    out = {k:add(v[k] for x in rows for v in x.values()) for k in ("new","repeat")}
    out["total"] = add(out.values())
    for tag,row in out.items():
        for name,a in row.items():
            base = row["path/frozen" if name.startswith("path/") else "cue/frozen"]
            check(a[1]==base[1]+a[8]-a[9] and a[1]<=a[2]<=a[7]<=a[0])
    for model in ("cue/","path/"):
        check(out["new"][model+"other"]==out["new"][model+"all"])
        check(out["new"][model+"same"]==out["new"][model+"frozen"])
    return out


def report(archive,tele):
    out = {}
    static = json.loads((u.HERE/"order_prompt.json").read_bytes())["folds"]
    path = json.loads((u.HERE/"order_path.json").read_bytes())["folds"]
    for tag,rows,split in u.recordset(archive,tele):
        for h,name in enumerate(u.NAMES):
            train = [r for r in rows if r.group in split[0] and r.owner!=h]
            test = [r for r in rows if r.group in split[2] and r.owner==h]
            check({r.group for r in train}.isdisjoint(r.group for r in test))
            label = tag+"/"+name
            batches = replay(train,test)
            metrics = combine([batches])["total"]
            check(metrics["cue/frozen"][:7]==static[label]["scores"]["cue"][:7])
            ref = path[label][s.MAIN]["full"]
            check(metrics["path/frozen"][:8]==ref[:7]+[ref[8]])
            out[label] = batches
    return dict(folds=out,summary=combine(list(out.values())),live=False)


if __name__=="__main__":
    print(u.tc.wire(report(*map(Path,sys.argv[1:]))),end="")
