"""Construct a non-nested proposal list by exact projected historical losses."""
from math import lcm

from replay import same


def transform(values):
    out=list(values)
    size=len(out)
    if not size or size&(size-1):
        raise ValueError("power of two")
    width=1
    while width<size:
        for start in range(0,size,width*2):
            for i in range(start,start+width):
                a,b=out[i],out[i+width]
                out[i],out[i+width]=a+b,a-b
        width*=2
    return out


class Surface:
    def __init__(self,b,c):
        same((len(b),len(c)),(256,256),"mask table")
        if min(c)<=0:
            raise ValueError("positive cost")
        rank={q:i for i,q in enumerate(sorted(set(b)))}
        self.ranks=[rank[v] for v in b]
        rel=[(v-c[0])/(v+c[0]) for v in c]
        scale=lcm(*(q.denominator for q in rel))
        self.value=[v.numerator*(scale//v.denominator) for v in rel]
        self.coeff=transform(self.value)
        self.divisor=scale*256
        same(transform(self.coeff),[x*256 for x in self.value],"Walsh inversion")

    def evaluate(self,degree):
        if degree==0:
            return [256*sum(self.value[1<<i] for i in range(8) if (m>>i)&1) for m in range(256)]
        if degree not in (1,2,4,8):
            raise ValueError("order")
        terms=[v if mask.bit_count()<=degree else 0 for mask,v in enumerate(self.coeff)]
        values=transform(terms)
        if degree==8:
            same(values,[x*256 for x in self.value],"full projection")
        return values


def propose(surfaces,degree,precision=40):
    # For each source use a common positive denominator. A fixed grid is
    # only a filter. Close comparisons are resolved by exact integer sums.
    size=len(surfaces)
    if size==0:
        raise ValueError("missing history")
    denominators=[s.divisor for s in surfaces]
    common=lcm(*denominators)
    scales=[common//d for d in denominators]
    ranks=[s.ranks for s in surfaces]
    values=[s.evaluate(degree) for s in surfaces]
    lower=[[(v<<precision)//d for v in row] for row,d in zip(values,denominators,strict=True)]
    masks=[0]
    selected=[0]*size
    visits=[]
    def narrow(keys,choices):
        approx={i:sum(row[m] for row,m in zip(lower,choices[i],strict=True)) for i in keys}
        best=min(approx.values())
        close=[i for i in keys if approx[i]<best+size]
        if len(close)==1:
            return close
        # Identical vectors of exact source losses have identical sums.
        columns={}
        for i in close:
            point=tuple(row[m] for row,m in zip(values,choices[i],strict=True))
            columns.setdefault(point,[]).append(i)
        if len(columns)==1:
            return close
        totals={column:sum(x*s for x,s in zip(column,scales,strict=True)) for column in columns}
        minimum=min(totals.values())
        return [i for col,amount in totals.items() if amount==minimum for i in columns[col]]
    for _ in range(7):
        choices={i:[i if row[i]<row[p] else p for row,p in zip(ranks,selected,strict=True)]
                 for i in range(256) if i not in masks}
        ties=narrow(list(choices),choices)
        secondary=narrow(ties,{i:[i]*size for i in ties})
        best=min(secondary)
        visits.append(dict(switches=sum(x!=y for x,y in zip(selected,choices[best],strict=True)),
                           tied=len(ties),secondary=len(secondary)))
        selected=choices[best]
        masks.append(best)
    same(len(set(masks)),8,"distinct options")
    return dict(masks=masks,updates=visits,order=degree,history=size)
