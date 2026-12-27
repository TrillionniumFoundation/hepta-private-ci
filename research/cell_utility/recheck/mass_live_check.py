"""Audit live SDK receipts by refitting both readouts before every round.

No SDK calls, engine, actor, recursive solver, or supplied learner state.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np
from .mass_inputs import N,PIN,need,panel,code,digest,teacher
from .mass_menu import inputs,PINS,features
from .mass_direct import best
from .mass_score import decision


def solve(x,y,support,base,lam):
    ix = np.flatnonzero(support)
    if not len(ix):
        return base
    u = x[ix]
    t = np.eye(base.shape[1])[y[ix]]
    # Dual solve centered at the initial prior. Independent of the rank-one updates.
    return base+u.T@np.linalg.solve(u@u.T+lam*np.eye(len(ix)),t-u@base)


def evaluate(root,doc,cached=False):
    need(doc["panel"]==PIN["panel"] and doc["prior"]==PINS["v"],"inputs")
    need(("control" not in doc and not cached) or
         (cached and doc.get("control")=="cached_actions"),"receipt type")
    y,lang,o = panel(root,False)
    x,p,*_ = inputs(root)
    x,y = x[:N],y[:N]
    region = o[y]
    rbase = np.zeros((64,18))
    base = 2*p
    groups = np.bincount(o)
    route,leaf = np.zeros((2,N),dtype=int)
    schedule = np.column_stack([np.flatnonzero(lang[:N]==k) for k in range(4)])
    need(schedule.shape==(178,4) and len(doc["results"])==3,"calls")
    check = []
    def models():
        return solve(x,region,route,rbase,4),solve(x,y,leaf,base,64)
    ext,_ = features(root,"v")
    def after():
        _,w = models()
        return decision(best(ext[:2200]@w))
    for j,(name,r) in enumerate(zip("sqm",doc["results"],strict=True)):
        who = 1<<j
        need(r["source"]==who and r["peak"]==4 and len(r["order"])==N,"teacher")
        proposed = teacher(root,name,o)[:N,1]
        singleton = int(np.sum(groups[o[proposed]]==1))
        expected = [0,0,0] if cached else [N,N-singleton,singleton]
        need(r["forwards"]==expected,"forward count")
        stamp = sha256()
        stats = Counter()
        hits = np.zeros((4,2),dtype=int)
        edits = [0,0]
        for b,rows in enumerate(schedule):
            order = r["order"][4*b:4*b+4]
            need(all(type(i) is int for i in order) and sorted(order)==sorted(rows),"round")
            h,w = models()
            s = x[rows]@w
            shared = best(s)
            first = best(x[rows]@h)
            allowed = o[None,:]==first[:,None]
            separate = best(np.where(allowed,s,-1e12))
            for i in order:
                k = lang[i]
                intent = int(proposed[i])
                service = int(o[intent])
                front = bool(region[i]==service)
                yes = bool(y[i]==intent)
                kind = "complete" if yes else ("prefix" if front else "reject")
                ar = int(front and route[i]==0)
                al = int(yes and leaf[i]==0)
                if front:
                    route[i] |= who
                if yes:
                    leaf[i] |= who
                edits[0] += ar
                edits[1] += al
                guess = [int(shared[k]),int(separate[k])]
                hits[k] += np.equal(guess,y[i])
                stats[kind] += 1
                stamp.update((code([i,*guess,service,intent,front,yes,kind,ar,al])+"\n").encode())
        need(dict(stats)==r["status"] and edits==r["edits"] and hits.tolist()==r["hits"],"admission")
        need(stamp.hexdigest()==r["events"],"prequential transcript")
        timing = r["elapsed"]
        need(set(timing)=={"judge","update","refit","shadow","outer"} and
             min(timing.values())>0 and 2*timing["outer"]>=sum(timing.values()),"clock")
        need(len(r["errors"])==4 and all(0<=e<1e-8 for e in r["errors"]),"reported residual")
        check.append(dict(key=name,forwards=expected,events=stamp.hexdigest(),
                          predictions=hits.sum(0).tolist(),second=after(),
                          accepted=edits,active=[int((a!=0).sum()) for a in (route,leaf)]))
    state = [digest([a.tolist(),np.where(a,y0,-1).tolist()]) for a,y0 in ((route,region),(leaf,y))]
    need(state==doc["states"],"support identity")
    withdrawal = []
    for who,r in zip((2,1,4),doc["revoked"],strict=True):
        need(who==r[0] and r[3]>0 and len(r[2])==4 and all(0<=e<1e-8 for e in r[2]),"withdrawal")
        lost = []
        for a in (route,leaf):
            lost.append([int(np.count_nonzero(a&who)),int(np.sum(a==who))])
            a &= ~who
        need(lost==r[1],"deleted")
        withdrawal.append(dict(who=who,remaining=[int(np.count_nonzero(a)) for a in (route,leaf)],
                               second=after()))
    need(not np.any(route|leaf) and np.array_equal(models()[1],base),"prior")
    return dict(cached=cached,runs=check,withdrawal=withdrawal,rounds=534,observed=3*N)


if __name__=="__main__":
    need(len(sys.argv)==3 or sys.argv[3:]==["--cached"],"arguments")
    print(code(evaluate(sys.argv[1],json.loads(Path(sys.argv[2]).read_bytes()),len(sys.argv)==4)))
