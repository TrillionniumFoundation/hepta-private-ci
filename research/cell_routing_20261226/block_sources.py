"""Frozen synthetic compositions and public next-character transfer."""
from collections import defaultdict
from pathlib import Path
from random import Random
import sys
import unicodedata

from context_reference import scores
from massive_panel import LANG,PIN,body,digest,keyset,order,read,require

TEXT_LANGS=LANG[:3]
SIZES=(32,96,256)


def synthetic(index):
    require(0<=index<24,"seed")
    rng=Random(52827000+index)
    v,d=8,4
    pairs=[(i,j) for i in range(v) for j in range(v)]
    shuffled=list(pairs)
    rng.shuffle(shuffled)
    initial=tuple(rng.uniform(-.25,.25) for _ in range(3*v*d))
    target=tuple(rng.uniform(-1.,1.) for _ in initial)
    cp={p:max(range(v),key=scores(target,v,d,*p).__getitem__) for p in pairs}
    random={p:rng.randrange(v) for p in pairs}
    return initial,shuffled,dict(cp=cp,random=random)


def trajectory(law,start,n):
    a,b=start
    seq=[]
    for _ in range(n):
        a,b=b,law[a,b]
        seq.append(b)
    return tuple(seq)


def normalized(s):
    values=[]
    for c in unicodedata.normalize("NFKD",s.lower()):
        if unicodedata.category(c).startswith("M"):
            continue
        values.append(c if "a"<=c<="z" else " ")
    return " ".join("".join(values).split())


def letters(s):
    return tuple(1 if c==" " else ord(c)-95 for c in s)


def examples(s):
    t=(0,0)+letters(s)+(0,)
    return tuple(zip(t,t[1:],t[2:]))


def prefix(train,amount):
    kept=[]
    for s in train[:amount]:
        if sum(len(w)+1 for w in kept)+len(s)+1>8192:
            break
        kept.append(s)
    return kept


def make(path):
    docs=read(path)
    primary=docs[TEXT_LANGS[0]]
    _,labels,_,ids=keyset(primary)
    sample=sorted(ids["train"],key=order)
    require(len(sample)==712,"training set")
    source=[normalized(primary[k][3]) for k in sample]
    train=[x for x in source if x]
    history=set()
    bins=defaultdict(list)
    for k,(part,domain,label,_) in primary.items():
        for lang in TEXT_LANGS:
            require(docs[lang][k][:3]==(part,domain,label),"language alignments")
        if part=="test":
            bins[label].append(k)
        else:
            history.add(k)
    held=[]
    for label in labels:
        z=sorted(bins[label],key=order)
        history.update(z[:112])
        held.extend(z[112:144])
    require(len(set(held))==len(held)>0 and set(held).isdisjoint(history),"held sources")
    reject={normalized(docs[lang][k][3]) for lang in TEXT_LANGS for k in history}
    groups={}
    removed={}
    for lang in TEXT_LANGS:
        group=[]
        seen=set()
        counts=dict(empty=0,prior=0,repeat=0)
        for k in sorted(held,key=order):
            y=normalized(docs[lang][k][3])
            if not y:
                counts["empty"]+=1
            elif y in reject:
                counts["prior"]+=1
            elif y in seen:
                counts["repeat"]+=1
            else:
                group.append(y)
                seen.add(y)
        require(len(group)>0 and sum(counts.values())+len(group)==len(held),"exclusions")
        groups[lang]=group
        removed[lang]=counts

    def summary(x):
        return dict(rows=len(x),events=sum(len(y)+1 for y in x),
                    long=sum(len(y)>=7 for y in x),digest=digest(x))
    details=dict(archive=PIN,sources=digest(sorted(held,key=order)),selected=len(held),
                 unidata=unicodedata.unidata_version,removed=removed,
                 train={str(n):summary(prefix(train,n)) for n in SIZES},
                 test={k:summary(g) for k,g in groups.items()})
    return details,train,groups


if __name__=="__main__":
    details,train,groups=make(Path(sys.argv[1]))
    with Path(sys.argv[2]).open("xb") as f:
        f.write(body(dict(details=details,train=train,groups=groups))+b"\n")
    sys.stdout.buffer.write(body(details)+b"\n")
