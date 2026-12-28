"""Sharp extrema over all permutations for the zero-borrowing ceiling."""
from fractions import Fraction
from itertools import permutations,product
from functools import lru_cache

from massive_panel import digest,require
from risk_input import Offer,REJECT

A,B,SERVICE,UNKNOWN=1,2,4,8


def earns(r,y):
    if not r.old:
        return 0
    if y<0:
        return SERVICE if y==-2 else UNKNOWN
    return int(r.a!=y)+2*int(r.b!=y)


def bound(rows,targets,order):
    # A correct choice (if feasible) and rejection both spend no error.
    have=hits=0
    for j in order:
        r=rows[j]
        y=targets[j]
        pay=earns(r,y)
        need=pay if r.old else 15
        hits+=int(y in r.pool and have&need==need)
        have|=pay
    return hits


def structure(rows,targets):
    gains=[earns(r,y) for r,y in zip(rows,targets,strict=True)]
    possible=[y in r.pool for r,y in zip(rows,targets,strict=True)]
    all_rows=set(range(len(rows)))
    free=[i for i,r in enumerate(rows) if r.old and not possible[i]]
    paid=[i for i,r in enumerate(rows) if r.old and possible[i]]
    new=[i for i,r in enumerate(rows) if not r.old]
    union=offered=0
    for j in free:
        union|=gains[j]
    for j in paid:
        offered|=gains[j]
    missing=offered&~union
    # All zero-opportunity witnesses first. Cover uncovered miss types,
    # preferring a shared witness. Place all new opportunities last.
    paid_first=sorted(paid,key=lambda j:-(missing&gains[j]).bit_count())
    order_hi=free+paid_first+new
    cover=int(bool(missing))
    cover+=int(missing==3 and not any(gains[j]==3 for j in paid))
    blocked=sum(possible[j] for j in new) if union|offered!=15 else 0
    hi=sum(possible)-blocked-cover
    # All new opportunities first. A singleton before a shared witness
    # can force two different first losses, but two shared rows cannot.
    paid_last=sorted(paid,key=lambda j:gains[j].bit_count())
    order_lo=new+paid_last+free
    bad=int(bool(offered))+int(offered==3 and any(gains[j] in (A,B) for j in paid))
    lo=len(paid)-bad
    require(set(order_lo)==set(order_hi)==all_rows and len(order_lo)==len(order_hi)==len(rows),"order")
    require(lo==bound(rows,targets,order_lo) and hi==bound(rows,targets,order_hi),"attainment")
    return dict(witnesses=union|offered,paid=offered,free=union,cover=cover,initial_loss=bad,
                old_hits=len(paid),new_hits=sum(possible[j] for j in new),blocked=blocked,
                low=lo,high=hi,low_order=digest(order_lo),high_order=digest(order_hi))


def uniform(rows,targets):
    # Count subsets of still missing witness types, not request-index sets.
    histogram=[0]*16
    for r,y in zip(rows,targets,strict=True):
        histogram[earns(r,y)]+=1
    size=[sum(c for bits,c in enumerate(histogram) if bits&mask) for mask in range(16)]
    total=Fraction(0)
    for r,y in zip(rows,targets,strict=True):
        if y not in r.pool:
            continue
        own=earns(r,y)
        need=own if r.old else 15
        for mask in range(16):
            if mask&need==mask:
                n=size[mask]-int(bool(mask&own))
                total+=Fraction((-1)**mask.bit_count(),1+n)
    return total


def delta(action,y):
    return (int(action!=REJECT and y>=0 and action!=y),
            int(action!=REJECT and y==-2),int(action!=REJECT and y==-1))


@lru_cache(maxsize=None)
def worst(a,b,x):
    scenarios=[]
    for y in range(-2,15):
        observed=delta(x,y)
        scenarios.append(tuple(u-v for r in (a,b)
                               for u,v in zip(observed,delta(r,y),strict=True)))
    return tuple(map(max,zip(*scenarios,strict=True)))


def all_actions(row,margin,budget):
    if budget is None:
        return row.pool
    a,b=(row.a,row.b) if row.old else (REJECT,REJECT)
    return tuple(x for x in row.pool if all(d<=budget+s for d,s in
                 zip(worst(a,b,x),margin,strict=True)))


def move(row,y,x,margin):
    a,b=(row.a,row.b) if row.old else (REJECT,REJECT)
    diff=[ref-now for action in (a,b) for ref,now in
          zip(delta(action,y),delta(x,y),strict=True)]
    return tuple(t+d for t,d in zip(margin,diff,strict=True))


def brute(rows,targets,idx,margin,room):
    if idx==len(rows):
        return 0,1
    r,y=rows[idx],targets[idx]
    best=-1
    count=0
    for x in (*all_actions(r,margin,room),REJECT):
        after=move(r,y,x,margin)
        require(min(after)>=-room,"debit")
        score,n=brute(rows,targets,idx+1,after,room)
        best=max(best,score+int(x>=0 and x==y))
        count+=n
    return best,count


def small():
    def example(old,a,b,y,pool=(0,1)):
        return Offer(0,old,a,b,a,a,pool,True,True),y
    alphabet=[example(True,0,0,y) for y in (-2,-1,0,1,2)]
    alphabet.extend(example(True,0,1,y) for y in (0,1,2))
    alphabet.append(example(True,0,1,2,(0,1,2)))
    alphabet.extend(example(False,0,1,y) for y in (0,-1))
    streams=paths=perms=0
    for stream in product(alphabet,repeat=3):
        rows,truth=zip(*stream,strict=True)
        streams+=1
        data=structure(rows,truth)
        scores=[bound(rows,truth,order) for order in permutations(range(3))]
        perms+=len(scores)
        require((min(scores),max(scores))==(data["low"],data["high"]) and
                Fraction(sum(scores),len(scores))==uniform(rows,truth),"extrema")
        for budget,expected in [(0,scores[0]),(1,sum(y in r.pool for r,y in stream))]:
            score,n=brute(rows,truth,0,(0,)*6,budget)
            require(score==expected,"complete path")
            paths+=n
    return dict(streams=streams,action_paths=paths,permutations=perms)
