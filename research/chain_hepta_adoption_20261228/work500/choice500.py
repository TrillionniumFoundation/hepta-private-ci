"""Offline B placement policy over measured per-position codec lengths, in bytes.
Inputs omit indexes, identity, and accounting common to all candidates.
C = best standalone, D = best with A, X = publish and replicate both.
"""
from fractions import Fraction as Q
from itertools import product,combinations
from typing import NamedTuple

GET=42
PUT=74
ROW=35
PREFIX=68
REPLICAS=2

def require(ok,why):
    if not ok:raise ValueError(why)

class Piece(NamedTuple):
    raw:int
    c:int
    d:int
    c_id:int
    d_id:int
    @property
    def saving(self):return self.c-self.d
    @property
    def miss(self):return self.raw+GET

def parse(lengths):
    data=[]
    for row in lengths:
        require(len(row)==5 and all(type(n)==int and n>0 for n in row),'length row')
        require(row[0]<=4096 and row[0]%4==0 and min(row[3:])<=4096,'legal sizes')
        c=min(range(3),key=row.__getitem__)
        d=min((3,4),key=row.__getitem__)
        data.append(Piece(row[0],row[c],row[d],c,d))
    require(data,'empty')
    return data

def lines(piece,prob,both):
    """Per piece (two PUTs including headers per encoding, one reader).
    Reader slope includes 35 bytes per encoded variant. Add shared prefix once.
    """
    p=Q(prob)
    require(0<=p<=1,'probability')
    c,d,r=piece.c,piece.d,piece.miss
    C=(REPLICAS*(c+PUT),Q(c+GET+ROW))
    D=(REPLICAS*(d+PUT),d+GET+ROW+(1-p)*r)
    result={'C':C,'D':D}
    if both:result['X']=(C[0]+D[0],p*d+(1-p)*c+GET+2*ROW)
    return result

def weight(nums,n):
    """None means reader only. Tie-break: lower read first, then lower PUT."""
    a,b=nums
    return (b if n is None else a+n*b,b,a)

def account(data,ps,plan):
    """Totals. ps may be 0/1 values for actual cache states or marginal probabilities."""
    require(len(ps)==len(plan)==len(data),'shape')
    a=0;b=Q(PREFIX);miss=Q(0);stored=0
    for part,p,opt in zip(data,ps,plan):
        pub,read=lines(part,p,True)[opt]
        a+=pub;b+=read
        if opt=='D':miss+=1-Q(p)
        stored+=REPLICAS*((part.c if opt!='D' else 0)+(part.d if opt!='C' else 0))
    variants=len(plan)+plan.count('X')
    metadata=PREFIX+variants*ROW
    gets=len(plan)+miss
    require(a==stored+REPLICAS*variants*PUT,'publication header')
    return dict(plan=plan,publish=a,reader=b,stored=stored,put=REPLICAS*variants,get=gets,
                descriptor=metadata,reader_body=b-GET*gets-metadata)

def choose(data,ps,readers=None,both=True,allow_refill=True):
    require(readers is None or readers>=0,'readers')
    plan=''
    for piece,p in zip(data,ps):
        options=lines(piece,p,both)
        if not allow_refill and p<1:del options["D"]
        plan+=min(options,key=lambda opt:weight(options[opt],readers))
    return account(data,ps,plan)

def population_switches(data,ps,both=True):
    """Supported frontier for publisher bytes + R times expected reader bytes, R >= 0.
    At equality take the right-hand minimizer. Exact rational R, no interpolation."""
    knots={Q(0)}
    for piece,p in zip(data,ps):
        for (a,b),(c,d) in combinations(lines(piece,p,both).values(),2):
            if b!=d and (c-a)/(b-d)>0:knots.add((c-a)/(b-d))
    out=[]
    for n in sorted(knots):
        r=choose(data,ps,n,both)
        if out and r['plan']==out[-1]['plan']:continue
        if out:
            old=out[-1]
            require(old['publish']+n*old['reader']==r['publish']+n*r['reader'],'crossing')
            require(old['reader']>r['reader'] and old['publish']<r['publish'],'tradeoff')
        out.append(dict(from_r=n,**r))
    require(out[-1]['reader']==choose(data,ps,None,both)['reader'],'asymptote')
    return out

def deterministic_pareto(data,cached):
    """All byte-nondominated pairs for a known cache and at most two piece sizes.
    One canonical representative per tied pair. Includes nonsupported points.
    When each saving is strictly positive and below the refill price, warm D
    dominates C, and for missing A all k-sized subsets of one size are dominated
    by the k largest savings. Tail length can differ.
    """
    require(len(data)==len(cached) and set(cached)<={0,1},'cache')
    require(all(0<x.saving<x.miss for x in data),'positive savings')
    groups={}
    for i,(x,p) in enumerate(zip(data,cached)):
        if not p:groups.setdefault(x.raw,[]).append(i)
    require(len(groups)<=2,'two sizes')
    col=[]
    for indices in groups.values():
        row=sorted(indices,key=lambda i:(-data[i].saving,i))
        col.append([row[:n] for n in range(len(row)+1)])
    candidates=[]
    for pick in product(*col):
        use={i for ids in pick for i in ids}
        plan=''.join('D' if hit or i in use else 'C' for i,hit in enumerate(cached))
        candidates.append(account(data,cached,plan))
    result=[]
    for q in sorted(candidates,key=lambda z:(z['publish'],z['reader'],z['plan'])):
        if not result or q['reader']<result[-1]['reader']:result.append(q)
    return result

def warm_thresholds(part,readers=None):
    """C vs D and C vs X vs D. Values outside [0,1] make an interval empty.
    X strictly best only for p in (x_after_c, x_before_d).
    """
    require(readers is None or readers>0,'positive cohort')
    r=Q(REPLICAS,readers) if readers is not None else Q(0)
    s=part.saving;w=part.miss
    require(0<s<w,'positive saving')
    return dict(d_after_c=1-(1+r)*s/w,
                x_after_c=(ROW+r*(part.d+PUT))/s,
                x_before_d=1-(ROW+r*(part.c+PUT))/(w-s))
