"""Ordered proposal subsets from additive exact marginal gains."""
from fractions import Fraction as F
from math import comb
from struct import pack,unpack
from ..reproduce import require


def send(q):
    require(isinstance(q,F) and q>=0,"gain")
    def num(x):
        return x.to_bytes(max(1,(x.bit_length()+7)//8),"big")
    a,b = num(q.numerator),num(q.denominator)
    return pack(">II",len(a),len(b))+a+b


def receive(packet):
    n,d = unpack(">II",packet[:8])
    require(n*d>0 and len(packet)==n+d+8,"exact sizes")
    value = F(int.from_bytes(packet[8:8+n],"big"),int.from_bytes(packet[8+n:],"big"))
    require(send(value)==packet,"canonical sum")
    return value


def value(rows,ids):
    return sum(max((r[i] for i in ids),default=F(0)) for r in rows)


def expectation(rows,k):
    n = len(rows[0])
    w = [F(comb(j,k-1),comb(n,k)) for j in range(n)]
    require(sum(w)==1,"maximum distribution")
    return sum(sum(p*x for p,x in zip(w,sorted(row),strict=True)) for row in rows)


def select(rows,k,peers):
    n = len(rows[0])
    require(0<k<=n and peers>0 and len(rows)%peers==0,"cardinality")
    require(all(len(r)==n and min(r)>=0 for r in rows),"nonnegative gains")
    best = [F() for _ in rows]
    chosen,steps = [],[]
    upper = None
    top = []
    group = len(rows)//peers
    for turn in range(k):
        options = [i for i in range(n) if i not in chosen]
        total = dict.fromkeys(options,F())
        cost = 0
        for p in range(peers):
            for i in options:
                gain = sum(max(F(),rows[j][i]-best[j]) for j in range(p*group,(p+1)*group))
                if p:
                    packet = send(gain)
                    cost += len(packet)
                    gain = receive(packet)
                total[i] += gain
        order = sorted(options,key=lambda i:(-total[i],i))
        if not turn:
            top = order[:k]
        m = order[0]
        current = sum(best)
        cap = current+sum(total[i] for i in order[:k])
        upper = cap if upper is None else min(upper,cap)
        chosen.append(m)
        best = [max(v,r[m]) for v,r in zip(best,rows,strict=True)]
        require(sum(best)==current+total[m]==value(rows,chosen),"marginal")
        steps.append(dict(id=m,gain=float(total[m]),objective=float(sum(best)),cap=float(cap),
                          up=cost,down=(peers-1)*max(1,((n-1).bit_length()+7)//8)))
    guarantee = 1-F(k-1,k)**k
    require(sum(best)>=upper*guarantee and sum(best)<=upper,"submodular bound")
    return chosen,top,dict(steps=steps,upper=float(upper),guarantee=float(guarantee),
                           bytes=sum(r["up"]+r["down"] for r in steps))
