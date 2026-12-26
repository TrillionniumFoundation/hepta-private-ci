"""An exact cumulative index for mixtures of two finite outward-rounded laws."""
from fractions import Fraction as F
from itertools import accumulate
from ...reproduce import require
from ..incremental.pool import Pool


class Snapshot:
    def __init__(self,side):
        self.mass = tuple(accumulate(side.levels,initial=0))
        self.value = tuple(accumulate((x*w for x,w in zip(side.points,side.levels)),initial=0))
        self.r = side.points
        self.scale = side.scale
        self.calls = side.calls
        require(self.mass[-1]==side.total and self.value[-1]==side.sum,"snapshot")

    def blend(self,other,t):
        require(0<=t<=1 and self.mass[-1]==other.mass[-1] and self.r is other.r,"blend")
        a,b = t.denominator-t.numerator,t.numerator
        n = self.mass[-1]*t.denominator
        def mass(i):
            return self.mass[i]*a+other.mass[i]*b
        def moment(i):
            return self.value[i]*a+other.value[i]*b
        i,j = 0,len(self.r)
        while j-i>1:
            k = (i+j)//2
            if 20*mass(k)<n:
                i = k
            else:
                j = k
        require(20*mass(i)<n<=20*mass(j),"tail cutoff")
        tail = -F(20*moment(i)+(n-20*mass(i))*self.r[i],self.scale*n)
        mean = F(moment(-1),self.scale*n)
        calls = F(a*self.calls+b*other.calls,n)
        return dict(mean=mean,calls=calls,pooled_CVaR95=tail,J=mean-tail/4-calls/100)


def mix(x,y,t):
    low,high = (a.blend(b,t) for a,b in zip(x,y,strict=True))
    z = {k:(low[k],high[k]) if k in ("mean","J") else (high[k],low[k]) for k in low}
    require(all(0<=b-a<F(1,10**18) for a,b in z.values()),"width")
    return z


def compile_laws(batches):
    pool = Pool({p for rows in batches.values() for i,row in rows for p in row["payoff"]})
    snapshots,boxes = {},{}
    for key,updates in batches.items():
        for i,row in updates:
            pool.update(i,row)
        x = snapshots[key] = Snapshot(pool.lower),Snapshot(pool.upper)
        boxes[key] = pool.metrics()
        require(mix(x,x,F())==boxes[key],"pure comparator")
    return snapshots,boxes
