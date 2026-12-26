"""Compare exact event unions with a scalar second-order extension."""
from ..direct_flight_cooperate.game import BITS,MASKS,METRICS,graph,score,ORDERS
from ..direct_flight.simulator import check,digest


def sign(n):
    return (n>0)-(n<0)


def project(records):
    support = {m:r for m,r in enumerate(records) if m.bit_count() in (1,2)}
    check(len(support)==36,"eight singleton and 28 pair")
    terms = {}
    for m,r in support.items():
        terms[m] = [v-sum(score(support[b])[i] for b in BITS if b&m and b!=m)
                    for i,v in enumerate(score(r))]
    approximation = [[] for _ in METRICS]
    exact = [[] for _ in METRICS]
    for m in MASKS:
        present = [k for k in support if k&m==k]
        union = 0
        for k in present:
            union |= support[k][0]
        check(union==records[m][0],"36 event records")
        for i,v in enumerate(score(records[m])):
            approximation[i].append(sum(terms[k][i] for k in present))
            exact[i].append(v)
    out = {}
    for name,j,k in zip(METRICS,exact,approximation,strict=True):
        old,new = graph(j),graph(k)
        errors = [abs(x-y) for x,y in zip(j,k,strict=True)]
        check(all(not errors[m] for m in MASKS if m.bit_count()<=2),"second-order fit")
        a,b = old["marginal"],new["marginal"]
        check(sum(a)==j[-1]*ORDERS and sum(b)==k[-1]*ORDERS,"efficiency")
        out[name] = dict(wrong=sum(int(bool(e)) for e in errors),total=sum(errors),
                         max=max(errors),endpoint=k[-1]-j[-1],
                         changes=sum(sign(x)!=sign(y) for x,y in zip(a,b,strict=True)),
                         reversals=sum(x*y<0 for x,y in zip(a,b,strict=True)),
                         exact=a,projected=b)
    return dict(projection=out,receipt=digest(records))
