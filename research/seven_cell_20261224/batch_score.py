"""Locked ordered-name predictions. No calls are executed. Publish aggregates only."""
from collections import Counter,defaultdict
from fractions import Fraction
from pathlib import Path
import sys
import numpy as np

from batch_fit import COPY,fit
from batch_native import Expand
from batch_view import DOMAINS,TEACHERS,panel
from room_data import check,digest,encode
from site_data import read,HERE

LOCK="6b62a8f9f3b31f641b3f4d34e14e152fb15a162dc06a0dde63f9a8c6ae864824"
NAMES=("plain","shape","single","copy","history","list")
INDEX=(("plain","plain"),("shape","shape"),("single","shape"),("copy","copy"),("history","copy"))


def infer(d,rows,net,api):
    x=np.array([s.x for s in rows],dtype=np.int64)
    values={key:x[:,:w.shape[0]]@w for key,(_,w) in net.items()}
    predictions={}
    for key,source in INDEX:
        names=net[source][0]
        guesses=[]
        for s,scores in zip(rows,values[source],strict=True):
            limited=key=="single" or (key=="history" and not s.prior)
            candidates=[j for j,y in enumerate(names)
                        if (not limited and 2<=s.n<=12 if y==COPY else not limited or len(y)<2)]
            best=max(scores[j] for j in candidates)
            winners=[names[j] for j in candidates if scores[j]==best]
            guess=winners[0] if len(winners)==1 else None
            if guess==COPY:
                guess=api.expand(d,s.n)
            guesses.append(guess)
        predictions[key]=guesses
    predictions["list"]=[api.expand(d,s.n) if 2<=s.n<=12 else proposal
                         for s,proposal in zip(rows,predictions["single"],strict=True)]
    return predictions


def ambiguity(rows,width):
    groups=defaultdict(Counter)
    for s in rows:
        groups[s.x[:width]][s.y]+=1
    a=Counter()
    for ys in groups.values():
        multi=[n for q,n in ys.items() if len(q)>=2]
        mixed=len(multi)<len(ys)
        a["groups"]+=1
        a["multi_groups"]+=bool(multi)
        a["all_exact_upper"]+=max(ys.values())
        a["multi_upper"]+=max(multi,default=0)
        a["mixed_examples"]+=sum(multi)*mixed
        a["zero_false_upper"]+=max(multi,default=0)*(not mixed)
    return dict(a)


def metrics(rows,predictions,seen):
    totals=Counter()
    by_task=defaultdict(list)
    for s,q in zip(rows,predictions,strict=True):
        exact=q==s.y
        call=bool(s.y)
        multi=len(s.y)>1
        proposed=q is not None and len(q)>1
        by_task[s.task].append(int(exact))
        totals.update(dict(steps=1,correct=int(exact),ties=int(q is None),
             calls=int(call),call_exact=int(call and exact),parallel=int(multi),
             declared=int(proposed),detected=int(multi and proposed),false=int(proposed and not multi),
             complete=int(multi and exact),repeat=int(multi and exact and len(set(s.y))==1),
             first=int(multi and not s.prior),first_hit=int(multi and not s.prior and exact),
             later=int(multi and s.prior),later_hit=int(multi and s.prior and exact),
             outside=int(multi and s.y not in seen),outside_hit=int(multi and s.y not in seen and exact)))
    v=sum(Fraction(sum(r),len(r)) for r in by_task.values())/len(by_task)
    return dict(**totals,tasks=len(by_task),macro=float(v),macro_fraction=[v.numerator,v.denominator])


def run(folder,lib):
    trained,meta=fit(folder)
    check(digest(encode(meta))==LOCK and encode(meta)==(HERE/"batch_lock.json").read_bytes(),"same heads")
    api=Expand(lib)
    report={}
    for d,domain in enumerate(DOMAINS):
        rows,archive=panel(folder,d,False)
        net=trained[domain]
        seen=set(net["shape"][0])
        pred=infer(d,rows,net,api)
        pooled={name:metrics(rows,p,seen) for name,p in pred.items()}
        panels={}
        for teacher in TEACHERS:
            idx=[i for i,s in enumerate(rows) if s.source==teacher]
            panels[teacher]={name:metrics([rows[i] for i in idx],[p[i] for i in idx],seen)
                             for name,p in pred.items()}
        limits={k:ambiguity(rows,w) for k,w in (("plain",129),("shape",158))}
        report[domain]=dict(archive=archive,pooled=pooled,panels=panels,limits=limits)
    return dict(lock=LOCK,domains=report,hia=api.report())


if __name__=="__main__":
    sys.stdout.buffer.write(encode(run(*map(Path,sys.argv[1:]))))
