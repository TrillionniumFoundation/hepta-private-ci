"""Test a handoff after a fixed number of external actions on historic simulations."""
from fractions import Fraction as F
from pathlib import Path
import json
import sys

import order_novel as b

f,u,check = b.f,b.u,b.check
DEPTHS = tuple(range(5))


def prefix_mass(lookup,q,y):
    p = F(1)
    for j,z in enumerate(y):
        v,n = lookup(y[:j],q,f.ARM)
        p *= F(v.get(z,0),n)
    return p


def handoff(lookup,q,prefix):
    def read(history,cue,arm):
        return lookup(prefix+history,cue,arm)
    seq,ok,prob,_ = f.p.solve(read,q,f.ARM,None)
    return seq if ok else None,prob


def fit(rows):
    lookup = f.p.edges(f.s.fit(rows,False))
    saved = {}
    def predict(q,prefix):
        if (q,prefix) not in saved:
            y,p = handoff(lookup,q,prefix)
            mass = prefix_mass(lookup,q,prefix)
            saved[q,prefix] = y,p,mass
        return saved[q,prefix]
    return predict


def inspect(baseline,assisted,y,d):
    check(0<=d<len(y))
    start,prior,_ = baseline
    answer,p,mass = assisted
    match = start is not None and start[:d]==y[:d]
    if match:
        check(start[d:]==answer and mass*p==prior and mass>0)
    before,after = start==y,answer==y[d:]
    check(not before or after)
    direct = start is not None and start[:1]==y[:1]
    return [1,d,len(y)-d,before,after,after and not before,before and not after,
            bool(answer) and answer[0]==y[d],answer==(),answer is None,
            mass>0,after and mass==0,match,not match and start is not None,start is None,
            before and match,after and not match,direct]


def empty():
    return {str(d):dict(local=[0]*18,shared=[0]*18,diff=[0]*6) for d in DEPTHS}


def combine(results):
    out = {g:empty() for g in b.GROUPS}
    for rows in results:
        for g,items in rows.items():
            for d,models in items.items():
                for k,v in models.items():
                    b.plus(out[g][d],k,v)
    return out


def fold(train,test,h):
    total = {g:empty() for g in b.GROUPS}
    for tick in sorted({t.number for t in test if t.owner==h}):
        past = [t for t in test if t.number<tick]
        own = [t for t in past if t.owner==h]
        seen,personal = {t.group for t in past},{t.group for t in own}
        models = dict(local=fit(train+own),shared=fit(train+past))
        for t in test:
            if t.owner!=h or t.number!=tick:
                continue
            y = t.target
            for d in DEPTHS:
                if len(y)<=d:
                    continue
                pred = {name:fn(t.cues,y[:d]) for name,fn in models.items()}
                values = {name:inspect(fn(t.cues,()),pred[name],y,d) for name,fn in models.items()}
                a,c = values["local"],values["shared"]
                values["diff"] = [c[4]>a[4],c[4]<a[4],c[7]>a[7],c[7]<a[7],
                                  pred["local"][0]!=pred["shared"][0],not (a[4] or c[4])]
                for g in ("all","unseen" if t.group not in seen else "known",
                          "first" if t.group not in personal else "repeat"):
                    for k,v in values.items():
                        b.plus(total[g][str(d)],k,v)
    return total


def report(archive,tele):
    reference = json.loads((u.HERE/"order_novel.json").read_bytes())["folds"]
    folds = {}
    for domain,rows,split in u.recordset(archive,tele):
        test = [t for t in rows if t.group in split[2]]
        for h,name in enumerate(u.NAMES):
            train = [t for t in rows if t.group in split[0] and t.owner!=h]
            key = domain+"/"+name
            result = fold(train,test,h)
            for g,r in result.items():
                for k,j in (("local",4),("shared",7)):
                    v = reference[key][g]["hits"]
                    check(r["0"][k][4]==r["1"][k][3]==v[j])
                    check(r["0"][k][0]==r["1"][k][0]==v[0])
                    check(r["1"][k][12]==r["0"][k][7])
            folds[key] = result
    summary = combine(folds.values())
    x = summary["unseen"]["1"]
    passed = x["shared"][4]>max(x["shared"][3],x["local"][4])
    return dict(folds=folds,summary=summary,passed=passed,live=False)


if __name__=="__main__":
    print(u.tc.wire(report(*map(Path,sys.argv[1:]))),end="")
