"""A second implementation uses binomial recursion in failure order and compares exact first crossings."""
from fractions import Fraction as Q
from functools import lru_cache
from itertools import product
import json
from pathlib import Path

from . import analyze as a

check=a.check
HERE=Path(__file__).parent


def laws(prob,limit):
    ok,all_=prob.numerator,prob.denominator
    fail=all_-ok
    row=[1]
    d=1
    for _ in range(limit):
        row=[first*ok+second*fail for first,second in zip(row+[0],[0]+row,strict=True)]
        d*=all_
        check(sum(row)==d)
        yield row,d


def inside(numer,denom,pair):
    lo,hi=pair
    check(0<=hi-lo<=1 and lo*denom<=a.DIST*numer<=hi*denom)


def verify(null,alternative,row,random=False):
    alpha=Q(row["alpha"])
    size=row["n"]
    best=(0,1)
    previous=best
    pairs=zip(laws(null,size),laws(alternative,size),strict=True)
    for n,((m,d),(v,t)) in enumerate(pairs,1):
        admitted=power=0
        for failures,amount in enumerate(m):
            if (admitted+amount)*alpha.denominator>alpha.numerator*d:
                break
            admitted+=amount
            power+=v[failures]
        allowance=alpha.numerator*d-alpha.denominator*admitted if random else 0
        scale=m[failures]*alpha.denominator
        check(0<=allowance<scale)
        if random:
            power,t=power*scale+allowance*v[failures],t*scale
        check((20*power>=19*t)==(n==size))
        if n==size:
            check(n-failures+1==row["cut"])
            inside(power,t,row["power"])
            inside(allowance,scale,row["adjacent"])
            if not random:
                inside(admitted,d,row["tail"])
            else:
                inside(alpha.numerator,alpha.denominator,row["tail"])
            inside(*previous,row["previous"])
            inside(*best,row["highest_previous"])
            return size
        previous=(power,t)
        if power*best[1]>best[0]*t:
            best=previous
    raise ArithmeticError("missing crossing")


def answers(size):
    """Enumerate every possible answer stream, including the unused suffix."""
    required=(size+1)//2
    wins=duration=0
    for seq in product((0,1),repeat=size):
        mass=9**sum(seq)
        yes=0
        for depth,bit in enumerate(seq,1):
            yes+=bit
            if max(yes,depth-yes)==required:
                wins+=mass*int(yes==required)
                duration+=mass*depth
                break
    @lru_cache(None)
    def robust(yes,no):
        if max(yes,no)==required:
            return Q(0)
        # Allow as many failures as the floor permits until the next failure
        # would terminate. Then respond correctly. Check the endpoint at every state.
        better,worse=robust(yes+1,no),robust(yes,no+1)
        check((no<required-1 and better<=worse) or (no==required-1 and better>=worse))
        return 1+((9*better+worse)/10 if no<required-1 else better)
    return Q(wins,10**size),Q(duration,10**size),robust(0,0)


def run():
    report=json.loads((HERE/"bounds.json").read_bytes())
    counts={}
    streams=0
    for tag,row in report["controls"].items():
        counts[tag]=verify(a.NULL,a.ALTERNATIVE,row,tag!="ideal")
    for k,item in report["summary"].items():
        size=int(k)
        rate,elapsed,maximum=answers(size)
        streams+=2**size
        check([str(x) for x in (rate,elapsed,maximum)]==[item[z] for z in ("rate","expected","worst_expected")])
        for tag,row in item["scenarios"].items():
            null=Q(row["null"])
            alt=Q(row["alternative"])
            check((alt>null)==row["separated"])
            if row["separated"]:
                counts[k+"/"+tag]=verify(null,alt,row)
    return dict(lengths=counts,checked_n=sum(counts.values()),answer_paths=streams)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
