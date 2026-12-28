"""Context fitting, exact Brier reconstruction and transfers between cold parents."""
from collections import Counter,defaultdict
from itertools import combinations
from lineage_source import check,digest

S=1024
D=6*S
BASE=(1,)*6
EMPTY=(0,)*21
PARENT=(6,0,0,0,0,0)
PAIRS=tuple(combinations(range(6),2))


def grid(n=6,left=6):
    if n==1:
        yield (left,)
    else:
        for x in range(left+1):
            for t in grid(n-1,left-x):
                yield (x,)+t


GRID=tuple(grid())
check(len(GRID)==len(set(GRID))==462 and sorted(GRID)==list(GRID))


def keys(h,w,x,z):
    return h,0,(x,z),(h,w),(h,x,z),(w,h//6,x,z)


def fit(days):
    counters=[defaultdict(Counter) for i in range(6)]
    for day in days:
        for h,w,x,z,y in day:
            for d,k in zip(counters,keys(h,w,x,z),strict=True):
                d[k][y]+=1
    return tuple({k:(v[1],v.total()) for k,v in d.items()} for d in counters)


def ratio(a,n,prior):
    return S*(2*a+1)//(2*n+2) if prior==S+1 else (S*a+4*prior)//(n+4)


def predict(model,visible,operation=ratio):
    aa=[d.get(k,(0,0)) for d,k in zip(model,keys(*visible),strict=True)]
    p=[operation(a,n,S+1) for a,n in aa[:4]]
    p+=[operation(*aa[4],p[0]),operation(*aa[5],p[2])]
    check(all(0<=v<=S for v in p))
    return tuple(p)


def inputs(model,days,operation=ratio):
    return [[(predict(model,row[:4],operation),row[-1]) for row in day] for day in days]


def blocks(group):
    check(len(group)==21)
    return [sum(group[21*i//10:21*(i+1)//10],[]) for i in range(10)]


def distance(rows):
    return tuple(sum((ps[i]-ps[j])**2 for ps in rows) for i,j in PAIRS)


def vec(u,v):
    return tuple(x+y for x,y in zip(u,v,strict=True))


def table(records,groups,names):
    order=records["accepted"]
    check(order[0]==names[0])
    raw={}
    for tag,index,score in records["trace"]:
        for i,v in zip(index,score,strict=True):
            check(raw.setdefault((tag,i),v)==v)
    def stats(first,last):
        allowed=names if first==0 else order
        l=tuple(sum(raw[k,i] for i in range(first,last)) if k in allowed else None for k in names)
        return l+distance([p for group in groups[first:last] for p,_ in group])
    return stats(0,6),stats(6,10)


def components(t,w,v):
    check(len(t)==21 and sum(w)==6 and min(w)>=0)
    a=sum(6*w[i]*t[i] for i in range(6) if w[i])
    b=sum(w[i]*w[j]*t[k] for k,(i,j) in enumerate(PAIRS,6))
    c=0 if v is None else sum((x-y)**2 for x,y in zip(w,v,strict=True))
    return a,b,c


def cost(a,b,c):
    check(0<=b<=a and 0<=c<=72)
    return a-b+c*S*S


def loss(t,w,v=None,op=cost):
    return op(*components(t,w,v))


def choose(train,valid,v,op=cost):
    def usable(w):
        return all(not n or z is not None for n,z in zip(w,valid[:6],strict=True))
    candidates=[w for w in GRID if usable(w)]
    w=min(candidates,key=lambda u:loss(train,u,v,op))
    saved=loss(valid,PARENT,None,op)-loss(valid,w,None,op)
    return dict(center=v,proposed=w,used=w if saved>0 else PARENT,
                saved=saved,accepted=saved>0,grid=len(candidates))


def center(state,op=cost):
    return min(GRID,key=lambda w:loss(state,w,BASE,op))


def unit(name,names):
    return tuple(6*int(name==k) for k in names)


def update(state,prior,train,valid,record,names,op=cost):
    old=center(state,op)
    shuffled=old[1:]+old[:1]
    arms={k:choose(train,valid,v,op) for k,v in (
        ("new",old),("previous",prior),("reset",BASE),("shuffle",shuffled),("pure",None))}
    ranked=min(record["accepted"],key=lambda n:sum(record["panel"][n]))
    used={n:a["used"] for n,a in arms.items()}
    for name in names:
        used[name]=unit(name,names)
    used.update(E=unit(record["external"],names),R=unit(ranked,names))
    after=vec(state,train)
    nxt=center(after,op)
    return dict(previous=prior,center=old,arms=arms,used=used,enter=digest(state),state=after,
                successor=nxt,exit=digest(after))


def output(ps,x,z,weights):
    values={name:sum(a*b for a,b in zip(ps,w,strict=True)) for name,w in weights.items()}
    values.update(hard=D*x if x==z else 3*D//4,Jeffreys=S*(2*x+2*z+1))
    check(all(0<=k<=D for k in values.values()))
    return values
