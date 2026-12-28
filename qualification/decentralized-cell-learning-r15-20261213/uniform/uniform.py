"""Anytime lower bounds from paired short/long measurements. No ledger amendments."""
from fractions import Fraction as F
import csv
from hashlib import sha256
import json
from math import prod
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PANEL = HERE.parent/'adoption/paired_tasks.csv'
SHA = 'e4426d44a991b8ba2f4fbf2ca35477e6cecb4b4ba6fc8f470144fa68da6f4502'
SCALE = 1_000_000
ALPHA = F(1,120)
VECTOR = 960
SUFFIX = 480
DEN = 16384
assert F(4,VECTOR) + F(2,SUFFIX)==ALPHA


def read(path):
    if sha256(path.read_bytes()).hexdigest()!=SHA:
        raise ValueError('different frozen observation file')
    pairs=[]
    with path.open() as source:
        for j,row in enumerate(csv.DictReader(source)):
            i,lo,e,pl,cl,p,c=map(int,[row[k] for k in
                  'i lower expanded parent_loss candidate_loss parent_calls candidate_calls'.split()])
            assert (i,lo)==(j//2,(5,14)[j%2]) and pl in (0,1) and cl in (0,1)
            assert 0<=e<=2048 and 0<=p<=256 and 0<=c<=256
            d=pl-cl
            f=e-2048+8*(p-c)
            assert -DEN//4<=f<=DEN//4
            if j%2:
                pairs.append((*left,d,f))
            else:
                left=d,f
    assert len(pairs)==128
    return pairs


def root_floor(x,t):
    """Largest integer k with k^t <= numerator/denominator."""
    a,b=x.numerator,x.denominator
    low=0
    high=1<<((a.bit_length()+t-1)//t)
    while low+1<high:
        m=(low+high)//2
        if b*m**t<=a:
            low=m
        else:
            high=m
    assert b*low**t<=a<b*high**t
    return low


def vector(pairs):
    """Inner products can be evaluated at arbitrary nonnegative prices after observing a prefix."""
    products=[1]*4
    base=[1,DEN//4,1,DEN//4]
    units=[1,DEN,1,DEN]
    output=[]
    for t,pair in enumerate(pairs,1):
        bound=[]
        for j,v in enumerate(pair):
            assert v>=-base[j]
            products[j]*=v+base[j]
            x=F(products[j]*SCALE**t,VECTOR*units[j]**t)
            bound.append(root_floor(x,t)-SCALE*base[j]//units[j])
        output.append(tuple(bound))
    return output


def endpoints(bounds,price,structural):
    result=[]
    for d,c in (bounds[:2],bounds[2:]):
        # These clips apply to a single-tower target under the proved action/fee contract.
        if structural:
            d=max(0,d)
        result.append((d+c*price)/F(SCALE))
    return result


def suffix(bounds,price,margin,structural):
    short,long=endpoints(bounds,price,structural)
    if long<=margin:
        return None
    if short>margin:
        return 0
    return 1+(SCALE*(margin-short))//(long-short)


def positive_suffix(pairs,B):
    """Certified full real intervals, with grid-rounded left endpoint. No grid union bound."""
    b=int(B*DEN)
    assert b==B*DEN
    left=[b+d*DEN+f for d,f,_,_ in pairs]
    right=[b+d*DEN+f for _,_,d,f in pairs]
    assert min(left+right)>=0
    threshold=SUFFIX*(SCALE*b)**len(pairs)
    def ok(i):
        return prod((SCALE-i)*a+i*r for a,r in zip(left,right))>=threshold
    # Log concavity on the entire interval extends both endpoint tests to every real point.
    if not ok(SCALE):
        return None
    low,high=-1,SCALE
    while low+1<high:
        m=(low+high)//2
        if ok(m):
            high=m
        else:
            low=m
    assert ok(high) and (not high or not ok(high-1))
    return high


def summarize(pairs):
    levels=vector(pairs)
    history=[]
    for name,B in [('range_only',F(5,4)),('single_tower',F(1,8))]:
        left=[positive_suffix(pairs[:n],B) for n in range(1,len(pairs)+1)]
        best=min((w,n) for n,w in enumerate(left,1) if w is not None)
        history.append(dict(rule=name,first_certified=next(n for n,w in enumerate(left,1) if w is not None),
                            last=left[-1],best_left=best[0],best_at=best[1],
                            fixed_prefixes={n:left[n-1] for n in (8,16,32,64,96,128)}))
    rows=[]
    for price in (F(0),F(1,2),F(1),F(2),F(4)):
        for structural in (False,True):
            a,b=endpoints(levels[-1],price,structural)
            rows.append(dict(price=str(price),single_tower=structural,
                             endpoints=list(map(str,(a,b))),
                             half_mix=str((a+b)/2),
                             long_share_millionths={str(h):suffix(levels[-1],price,h,structural)
                                                    for h in (F(0),F(1,20),F(1,10),F(1,5))}))
    return dict(panel_sha256=SHA,hypothetical_total=str(ALPHA),vector_per_component='1/960',
                suffix_per_rule='1/480',pairs=len(pairs),coordinate_order='D_short F_short D_long F_long',
                vector_millionths={n:levels[n-1] for n in (8,16,32,64,96,128)},
                all_prices=rows,stationary_suffix_millionths=history,
                issued_risk_budget=False,prospective_validation=False)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    path=Path(sys.argv[1]) if len(sys.argv)>1 else PANEL
    print(json.dumps(summarize(read(path)),indent=2,sort_keys=True))
