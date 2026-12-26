"""Independent exact check on all 1,040 integer thresholds using loss atoms."""
from collections import Counter
from fractions import Fraction as F
from math import lcm
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent


def tally():
    # Duration generating polynomial iterated six times. For price j,
    # count the pairs with both slots at least as expensive and subtract
    # those where both are strictly more expensive. An unavailable slot
    # is treated as infinity.
    durations={0:1}
    for _ in range(6):
        v=Counter()
        for k,n in durations.items():
            for x in (1,2,3,6):
                v[k+x]+=n
        durations=v
    data=Counter()
    for length,n in durations.items():
        for price,h in zip((8,40,96),(6,5,4),strict=True):
            for delay in (1,2,4):
                for failure in (0,10,25):
                    data[length*delay+price,failure]+=n*(h*h-(h-1)**2)
    return data


def net(c,f,p,u):
    def score(y):
        return y-5*max(0,-y-u)
    return (100-f)*(p*score(800-c)+(1-p)*score(-800-c))+f*score(-c)-4800


def extreme(c,f,r):
    # Interpolate the p at which the support at zero changes sign.
    lo,hi=net(c,f,0,0),net(c,f,1,0)
    return min(r,F(-lo,hi-lo))


def verify():
    doc=json.loads((HERE/"roof.json").read_bytes())
    data=tally()
    total=4*sum(data.values())
    if total!=doc["total"] or len(data)!=405:
        raise ValueError("invalid public population")
    items=[(c,f,n,extreme(c,f,r)) for (c,f),n in data.items()
           for r in (F(6,10),F(75,100),F(9,10))]
    d=lcm(*(p.denominator for c,f,n,p in items))
    # Values at t=0, and two possible slopes as the failure and
    # error atoms respectively exit the tail. Compute on a common grid.
    lines=[]
    for c,f,n,p in items:
        start=net(c,f,p,0)*d
        if start.denominator!=1 or start>0:
            raise ValueError("bad common denominator")
        error=5*(100-f)*(d-d*p.numerator//p.denominator)
        lines.append((c,n,start.numerator,5*f*d,error))
    best=F(0)
    where=[]
    for u in range(1,1041):
        gain=sum(n*max(0,k+first*min(c,u)+last*min(800+c,u)) for c,n,k,first,last in lines)
        v=F(gain,100*d*total*u)
        if v>best:
            where=[]
            best=v
        if best==v:
            where.append(u)
    limits=doc["envelope"]
    if where!=[limits["maximum_at"]] or not F(limits["ratio_lower"])<=best<=F(limits["ratio_upper"])<F(1,4):
        raise ValueError("wrong endpoint")
    return dict(exact=str(best),units=1040,unique_max=where[0],denominator_bits=d.bit_length())


if __name__=="__main__":
    print(json.dumps(verify(),sort_keys=True,indent=2))
