"""Independent vote recomputation, including disagreements within a task and all training grids."""
from collections import defaultdict,Counter
from fractions import Fraction
from itertools import product
from pathlib import Path
import sys

from repeat_fit import (observations,TYPES,DOMAINS,NEIGHBORS,dictionary,digest,encode,check,
                        ballot,decide,expanded,Vote,HERE)
from site_data import read


def reference(table,omit,method,x):
    scores=defaultdict(list)
    for task,features,n in table.get(method,()):
        if omit!=task:
            j=Fraction(len(x.intersection(features)),len(x.union(features)))
            scores[task].append((int(j*1048576+Fraction(1,2)),n))
    result=[]
    for owner,values in sorted(scores.items()):
        hi=max(values)[0]
        answers={n for amount,n in values if amount==hi}
        if len(answers)==1:
            result.append((hi,owner,answers.pop()))
    result.sort(key=lambda v:-v[0])
    return result


def choice(seq,k,weighted):
    bins=[0]*11
    for s,t,n in seq[:k]:
        bins[n-2]+=(s*s+2*s+1) if weighted else 1
    return 2+bins.index(max(bins))


def run(lib,folder=None):
    api=Vote(lib)
    summary={}
    tests=[]
    variants=(frozenset("a"),frozenset("ab"),frozenset("b"))
    for x,y,z in product(variants,repeat=3):
        for u in (2,4,12):
            archive={3:[("one",x,2),("one",y,u),("other",z,3),("three",x,12)]}
            for task,method,f in product(("one","other","none"),(3,2),variants):
                seq=reference(archive,task,method,f)
                check(seq==ballot(archive,task,method,f)[0],"tie or same task")
                for k,weighted in product(NEIGHBORS,(0,1)):
                    n=choice(seq,k,weighted)
                    check(n==decide(api,seq,k,weighted),"same counts")
                    tests.append(n)
    summary["synthetic"]=dict(decisions=len(tests),digest=digest(encode(tests)))
    if folder:
        lock=read(HERE/"repeat_lock.json")
        for d,name in enumerate(DOMAINS):
            train=observations(folder,d,True)
            counts=Counter()
            for training,panel in ((True,train),(False,observations(folder,d,False))):
                rows,base,ctx,_=panel
                for view in TYPES:
                    table=dictionary(train,view)
                    decisions=defaultdict(list)
                    for i,r in enumerate(rows):
                        if len(r.y)<2 or (training and (len(set(r.y))>1 or len(r.y)>12)):
                            continue
                        x=expanded(base[i],*ctx[i][:2],view)
                        seq=reference(table,r.task,r.y[0],x)
                        check(seq==ballot(table,r.task,r.y[0],x)[0],"exact fractions")
                        for k,w in product(NEIGHBORS,(0,1)):
                            val=choice(seq,k,w)
                            check(val==decide(api,seq,k,w),"all configurations")
                            decisions[k,w].append(val)
                            counts["training" if training else "known_method"]+=1
                    if training:
                        for c in lock["domains"][name]["configs"]:
                            if c["view"]==view:
                                check(c["trace"]==digest(encode(decisions[c["k"],c["kind"]])),"lock")
            summary[name]=dict(counts)
    return dict(comparisons=summary,api=api.stats())


if __name__=="__main__":
    sys.stdout.buffer.write(encode(run(*map(Path,sys.argv[1:]))))
