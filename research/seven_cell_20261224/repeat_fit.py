"""Group-out selection for repeat length, conditional on a proposed method."""
from collections import Counter,defaultdict
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import sys

from batch_view import DOMAINS
from repeat_view import observations,TYPES,expanded,cases
from repeat_native import Vote,Q
from room_data import check,digest,encode
from site_data import HERE

PLAN="d79231ddb79871b62e1b2b86ca830a69d3f0002b"
NEIGHBORS=(1,3,7,128)


def repeatable(y):
    return 2<=len(y)<=12 and len(set(y))==1


def usable(rows):
    return [i for i,r in enumerate(rows) if repeatable(r.y)]


def dictionary(train,key):
    rows,recent,ctx,meta=train
    table=defaultdict(list)
    for i in usable(rows):
        r=rows[i]
        t,u,_=ctx[i]
        table[r.y[0]].append((r.task,expanded(recent[i],t,u,key),len(r.y)))
    return table


def ballot(table,task,method,x):
    best={}
    work=0
    for other,record,count in table.get(method,()):
        if other==task:
            continue
        work+=1
        overlap=len(record & x)
        width=len(record)+len(x)-overlap
        s=(2*Q*overlap+width)//(2*width)
        if other not in best or best[other][0]<s:
            best[other]=(s,{count})
        elif best[other][0]==s:
            best[other][1].add(count)
    out=sorted(((s,o,min(ns)) for o,(s,ns) in best.items() if len(ns)==1),key=lambda z:(-z[0],z[1]))
    check(len(out)<=128,"training owner capacity")
    return out,dict(comparisons=work,owners=len(best),ambiguous=len(best)-len(out),
                    unsupported=int(not out),unseen=int(not best))


def decide(api,votes,k,kind):
    mass=Counter()
    used=Counter()
    for sim,_,count in votes[:k]:
        mass[count]=api.add(sim,used[count],mass[count],kind)
        used[count]+=1
    return min(mass,key=lambda n:(-mass[n],n)) if mass else 2


def accuracy(rows,idx,pred):
    hits=Counter()
    counts=Counter()
    for i,n in zip(idx,pred,strict=True):
        task=rows[i].task
        hits[task]+=int(len(rows[i].y)==n)
        counts[task]+=1
    ok=sum(hits.values())
    mean=sum(Fraction(hits[t],counts[t]) for t in counts)/len(counts)
    return mean,ok


def key_inputs(files):
    return {k:digest((HERE/k).read_bytes()) for k in files}


def fit(root,lib):
    cases()
    api=Vote(lib)
    result={}
    for d,name in enumerate(DOMAINS):
        train=observations(root,d,True)
        rows,recent,ctx,meta=train
        idx=usable(rows)
        top=None
        configs=[]
        audit={}
        for view in TYPES:
            table=dictionary(train,view)
            rolls=[]
            stats=Counter()
            signature=sha256()
            for i in idx:
                t,u,_=ctx[i]
                feat=expanded(recent[i],t,u,view)
                signature.update(encode(sorted(feat)))
                ballots,work=ballot(table,rows[i].task,rows[i].y[0],feat)
                stats.update(work)
                rolls.append(ballots)
            audit[view]=dict(**stats,digest=signature.hexdigest(),ballots=digest(encode(rolls)))
            for k in NEIGHBORS:
                for kind in (0,1):
                    pred=[decide(api,votes,k,kind) for votes in rolls]
                    pair=accuracy(rows,idx,pred)
                    spec=dict(view=view,k=k,kind=kind)
                    configs.append(dict(**spec,mean=str(pair[0]),hits=pair[1],trace=digest(encode(pred))))
                    if top is None or pair>top:
                        top=pair
                        selected=spec
        result[name]=dict(training=meta,support=len(idx),owners=len({rows[i].task for i in idx}),
                          audit=audit,configs=configs,selected=selected)
    return dict(plan=PLAN,domains=result,native=api.stats(),
                inputs=key_inputs(["intent_lock.json","repeat_fit.py","repeat_native.py","repeat_view.py",
                                   "repeat_build.json","batch_inputs.json","batch_view.py","intent_fit.py"]))


if __name__=="__main__":
    sys.stdout.buffer.write(encode(fit(*map(Path,sys.argv[1:]))))
