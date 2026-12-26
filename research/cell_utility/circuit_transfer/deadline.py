"""One final observation at the target tick. Pure policy and finite public law."""
from collections import Counter
from fractions import Fraction as F
from itertools import product
from functools import lru_cache

RATE = (60,75,90)
FAIL = (0,2,5)  # units of 1/20
DUR = (1,2,3,6)  # quarters
LAT = (1,2,4)  # units of 1/200
PRICE = (8,40,96)  # units of 1/800
GUARD = F(1,1<<36)
GRID = 4096


def require(ok,tag):
    if not ok:
        raise ValueError(tag)


def calibrate(matrix):
    q = [[F(float(x)) for x in row] for row in matrix]
    require(len(q)==2 and all(len(row)==2 and min(row)>0
                and abs(sum(row)-1)<F(1,10**10) for row in q),"decoder")
    q = [[x/sum(row) for x in row] for row in q]
    return tuple(min((q[i][i]*r+q[1-i][i]*(100-r))*GRID//100
                     for i in (0,1)) for r in RATE)


def encode(p):
    require((p["deadline"],p["target_tick"],p["initial_budget"])==(6,6,3),"schema")
    def take(x,choices,scale):
        for u in choices:
            if x==u/scale:
                return u
        raise ValueError("off domain")
    durations = [take(x,DUR,4) for x in p["duration"]]
    require(len(durations)==6,"time")
    latency = sum(durations)*take(p["latency_price"],LAT,200)
    fee = []
    for tick in (4,5):
        d = p["read_delay"][tick]
        require(d in (1,2),"delay")
        fee.append(take(p["read_price"][tick],PRICE,800) if tick+d==6 else 0)
    return (latency,*fee,take(p["reliability"][5],RATE,100),take(p["failure_probability"],FAIL,20))


def margin(b,f,c):
    require(0<=b<=1 and 0<=f<=1 and 0<=c<=1,"range")
    return (1-f)*(b*(7+5*c)-6)-6*c-F(3,50)


@lru_cache(None)
def lower(u,b,f):
    require(type(u)==type(b)==type(f)==int and 0<=u<800 and 0<=b<=GRID and f in FAIL,"domain")
    c = F(u,800)+GUARD
    slope = (1-F(f,20))*(7+5*c)
    return margin(F(b,GRID),F(f,20),c),slope


def select(code,table):
    latency,a,d,r,f = code
    require(type(latency)==int and 6<=latency<=144 and r in RATE and f in FAIL
            and a in (0,*PRICE) and d in (0,*PRICE),"features")
    b = table[RATE.index(r)]
    best = (None,F(),F(),0)
    for k,extra in ((4,a),(5,d)):
        if extra:
            score,slope = lower(latency+extra,b,f)
            if score>best[1]:
                best = k,score,slope,latency+extra
    return best


def action(k,s):
    """Stop on off-path histories. Called before each new action."""
    if k is None:
        return 0
    require(k in (4,5),"slot")
    t = s["tick"]
    if s["terminal"] or s["broken"] or not 0<=t<=6:
        return 0
    due = dict(source_tick=k,due_tick=6) if k<t<6 else None
    if s["pending"]!=due or s["budget"]!=3-int(t>k):
        return 0
    hist = s["history"]
    if t<6:
        return 0 if hist else (2 if t==k else 1)
    if len(hist)!=1:
        return 0
    h = hist[0]
    if h["observation_tick"]!=6 or h["source_tick"]!=k or h["observation"] not in (0,1):
        return 0
    return 4+int(h["observation"])


def domain():
    totals = Counter(map(sum,product(DUR,repeat=6)))
    slots = {0:3,8:1,40:1,96:1}
    for t,h,u,v,r,f in product(totals,LAT,slots,slots,RATE,FAIL):
        yield (t*h,u,v,r,f),totals[t]*slots[u]*slots[v]


def population(table):
    n = count = picked = 0
    covered = F()
    score = slope = F()
    tol = F(1)
    slots = Counter()
    for code,w in domain():
        count += 1
        n += w
        k,s,g,_ = select(code,table)
        if k is not None:
            picked += w
            slots[str(k)] += w
            covered += w*(1-F(code[-1],20))
            score += w*s
            slope += w*g
            tol = min(tol,s/g)
    require(n==4**6*3*36*3*3,"domain count")
    return dict(table=list(table),worlds=n,groups=count,active=picked,slots=dict(slots),
                rate=str(F(picked,n)),coverage=str(covered/n),mean_calls=str(1+6*F(picked,n)),
                lower=str(score/n),sensitivity=str(slope/n),break_even=str(score/slope) if picked else None,
                uniform_slack=str(tol) if picked else None)
