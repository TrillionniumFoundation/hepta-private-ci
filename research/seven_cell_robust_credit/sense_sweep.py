"""Independent rational proof of optimality. Reads only M4 and the claimed optima."""
from fractions import Fraction as Q
from hashlib import sha256
from itertools import combinations
from math import lcm
from pathlib import Path
import json
import sys
from sense_replay import HERE,BREAKS,STEPS,source,train,feature,require,cost


def rebuild(repo):
    a=source(repo,"Train",88,"2393f4c26e7e002b3df8d173d83902ab26596928")
    b=source(repo,"Test",14,"141594f92a932b99000c0566d94f0130ee3ec635")
    all_positions=[]
    unique=[]
    seen=set()
    for prefix,tail in zip(a,b,strict=True):
        series=prefix+tail
        denom=sum((series[k+1]-series[k])**2 for k in range(21)) or 21*10**12
        values=train(series,(range(22,64),range(65,86)),denom)
        for t in STEPS:
            v=values[8+feature(series[:t],denom)]
            g=values[0]
            p=values[1+t%7]-g
            e=v-g if v is not None else Q(0)
            d=lcm(g.denominator,p.denominator,e.denominator)
            w=cost(series[t+1]-series[t-1],denom)-cost(series[t+1]-series[t],denom)-64
            item=(int(g*d),int(p*d),int(e*d),w)
            all_positions.append(item)
            if series not in seen:
                unique.append(item)
        seen.add(series)
    return all_positions,unique


def slices(cuts):
    seq=sorted(cuts)
    yield from seq
    for a,b in zip(seq,seq[1:]):
        yield (a+b)/2


def sweep(local):
    cuts={Q(0),Q(1)}
    for (a,b,c,_),(u,v,w,_) in combinations(local+[(0,0,1,0),(1,0,-1,0)],2):
        if b*w!=c*v:
            x=Q(c*u-w*a,b*w-c*v)
            if 0<x<1:
                cuts.add(x)
    optimum=-10**20
    for x in slices(cuts):
        heights={Q(0),Q(1)}
        for a,b,c,_ in local:
            if c:
                y=-(a+b*x)/c
                if 0<y<1:
                    heights.add(y)
        h,k=x.numerator,x.denominator
        for y in slices(heights):
            r,t=y.numerator,y.denominator
            total=sum(w for a,b,c,w in local if (a*k+b*h)*t+c*r*k>0)
            optimum=max(optimum,total)
    return optimum


def verify(data,claimed,lo):
    optimum=claimed["net"]
    x,y=map(Q,claimed["at"])
    require(lo<=x<=1 and lo<=y<=1)
    mask=bytes(int(a+b*x+c*y>0) for a,b,c,_ in data)
    require(sum(w*z for (*_,w),z in zip(data,mask,strict=True))==optimum)
    require(sum(mask)==claimed["orders"] and sha256(mask).hexdigest()==claimed["digest"])
    require(sum(w for *_,w in data)==claimed["always"])
    stats=[0,0,0]
    # We transform each sub-box to the unit square, with no machine-size arithmetic.
    def check(lines,base,k):
        free=[]
        for a,b,c,w in lines:
            corners=(a,a+b,a+c,a+b+c)
            if min(corners)>0:
                base+=w
            elif max(corners)>0:
                free.append((a,b,c,w))
        if base+sum(max(0,w) for _,_,_,w in free)<=optimum:
            stats[0]+=1
        elif k>=18 or len(free)<=5:
            stats[1]+=1
            require(base+sweep(free)<=optimum)
        else:
            stats[2]+=1
            for i in (0,1):
                for j in (0,1):
                    check([(2*a+i*b+j*c,b,c,w) for a,b,c,w in free],base,k+1)
    check([(a+lo*(b+c),(1-lo)*b,(1-lo)*c,w) for a,b,c,w in data],0,0)
    require(stats[0]+stats[1]==1+3*stats[2])
    return dict(pruned=stats[0],sweeps=stats[1],splits=stats[2],closed=optimum)


def audit(repo):
    proof=HERE/"sense_faces.json"
    digest=sha256(proof.read_bytes()).hexdigest()
    require(digest=="3dabb4ae9b9c35458ef2736d0632af4fe5343996bdd7d974c3392d9b81220be5")
    ref=json.loads(proof.read_bytes())
    data,clean=rebuild(repo)
    primary={name:verify(d,ref[name],start) for name,d,start in (("unit",data,0),("wide",data,-1),("dedup",clean,-1))}
    groups=[verify(data[14*i:14*j],r,-1) for i,j,r in zip(BREAKS[:-1],BREAKS[1:],ref["groups"],strict=True)]
    require(sum(item["closed"] for item in groups)==ref["sum_separate"])
    return dict(primary=primary,groups=groups,proof=digest,source=sha256(Path(__file__).read_bytes()).hexdigest())


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1])),sort_keys=True,indent=2))
