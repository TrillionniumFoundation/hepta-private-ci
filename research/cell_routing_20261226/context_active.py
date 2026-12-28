"""Recover a relabelled binary sum operation from a bounded sequence of visible outputs."""
from dataclasses import dataclass
from random import Random

from context_reference import Context
from context_tree import basis,generate,require


class Mismatch(ValueError):
    pass


def fit_limit(v):
    require(type(v) is int and v in (4,8,16),"alphabet")
    return 3*v-3-(v.bit_length()-1)


@dataclass(frozen=True)
class Predictor:
    left: tuple
    right: tuple
    order: tuple

    def __call__(self,p,q):
        return self.order[self.left[p]^self.right[q]]

    def model(self):
        v=len(self.order)
        rows=[self.order.index(t) for t in range(v)]
        return Context(v,v,basis(v,self.left,1.)+basis(v,rows,1./v)+basis(v,self.right,1.))


def infer(v,ask):
    """Only ask(i,j) can expose a target. All internal maps act on observed symbols."""
    limit=fit_limit(v)
    recorded={}

    def sample(p,q):
        require(0<=p<v and 0<=q<v and (p,q) not in recorded and len(recorded)<limit,"query")
        label=ask(p,q)
        require(type(label) is int and 0<=label<v,"label")
        recorded[p,q]=label
        return label

    row=tuple(sample(0,q) for q in range(v))
    origin=row[0]
    col=(origin,)+tuple(sample(p,0) for p in range(1,v))
    fixed=Predictor(tuple(x^origin for x in col),row,tuple(range(v)))
    try:
        active=complete(row,col,sample)
        require(len(recorded)==limit,"query count")
        if any(active(*key)!=val for key,val in recorded.items()):
            raise Mismatch("replay")
        reason=None
    except Mismatch as exc:
        active=None
        reason=str(exc)
    checked=fixed if all(fixed(*k)==val for k,val in recorded.items()) else None
    return (fixed,checked,active),recorded,reason


def complete(row,col,sample):
    v=len(row)
    origin=row[0]
    if len(set(row))!=v or len(set(col))!=v:
        raise Mismatch("nonbijective margins")
    index={x:j for j,x in enumerate(row)}
    identity=tuple(range(v))
    translations=[identity]
    while len(translations)<v:
        selected={g[origin] for g in translations}
        image=next(x for x in identity if x not in selected)
        p=col.index(image)
        fresh=[None]*v
        remaining=set(identity)
        while remaining:
            x=origin if origin in remaining else min(remaining)
            if x==origin:
                y=image
            elif len(remaining)==2 and len(translations)==1:
                y=next(t for t in remaining if t!=x)
            else:
                y=sample(p,index[x])
            left=[g[x] for g in translations]
            right=[g[y] for g in translations]
            joined=set(left+right)
            if len(joined)!=2*len(translations) or not joined<=remaining:
                raise Mismatch("inconsistent orbit")
            for a,b in zip(left,right,strict=True):
                fresh[a]=b
                fresh[b]=a
            remaining-=joined
        translations.extend([tuple(fresh[t] for t in g) for g in translations])
    order=tuple(g[origin] for g in translations)
    require(len(set(order))==v,"nonregular action")
    label={x:i for i,x in enumerate(order)}
    return Predictor(tuple(label[x] for x in col),tuple(label[x] for x in row),order)


def recover(v,events):
    """Recompute only from a retained trace. Missing evidence cannot reuse an old fit."""
    require(type(events) is dict,"events")
    try:
        models,seen,reason=infer(v,lambda p,q:events[p,q])
    except KeyError:
        return None
    return models[2] if reason is None and seen==events else None


def panel(v,index):
    *_,tasks=generate(v,index)
    rng=Random(52871000+1000*v+index)
    def shuffle():
        x=list(range(v))
        rng.shuffle(x)
        return x
    a,b,c=shuffle(),shuffle(),shuffle()
    tasks["cyclic"]={(i,j):c[(a[i]+b[j])%v] for i in range(v) for j in range(v)}
    return tasks
