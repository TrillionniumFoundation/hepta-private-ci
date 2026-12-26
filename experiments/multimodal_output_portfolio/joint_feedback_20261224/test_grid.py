"""Check minimax rounding by direct enumeration of full policy trees."""
import itertools
import numpy as np
from debit import UNIT, LIMIT, REFUSE, debit, reserve
from resource_grid import C, DIAMETER, require, compile_table, packets, splits


def evaluate(plan,y,price,unit,n,m):
    t=plan.reshape(-1,4)
    raw=y.reshape(-1,4)
    worst=0.
    for k in range(n*m):
        i,j=k//m,n+k
        a,b=t[i],t[j]
        d=np.abs(a/unit-raw[i])+np.abs(b/unit-raw[j])
        q=2*DIAMETER**2*d
        gap=abs(sum((ai/unit+bi/unit-ri-rj)*p for ai,bi,ri,rj,p in zip(a,b,raw[i],raw[j],C)))
        worst=max(worst,sum(q)/8+max(q)/2+price*gap/256)
    return worst


def brute(t,cap,unit,price):
    n,m=splits(t)
    best,late=np.inf,np.inf
    for v in itertools.product(*(sorted({int(np.floor(x*unit)),int(np.ceil(x*unit))}) for x in t)):
        y=np.asarray(v)
        if any(max(np.add(z[1:5],z[5:]))>unit or sum((z[j+1]+z[j+5])*C[j] for j in range(4))>cap*unit
               for z in packets(y,cap)):
            continue
        loss=evaluate(y,t,price,unit,n,m)
        best=min(best,loss)
        if np.array_equal(y[:n*4],np.floor(t[:n*4]*unit)):
            late=min(late,loss)
    return late,best


def test():
    rng=np.random.default_rng(408)
    count=0
    for d in (8,16,24):
        for a in range(28):
            width=1+a%6
            cap=(8,16,32)[a%3]
            y=rng.random(d)
            y[rng.choice(d,d-6,replace=False)]=0.
            n,m=splits(y)
            v=y.reshape(-1,4)
            combined=np.repeat(v[:n],m,axis=0)+v[n:]
            y/=max(1.,combined.max(),np.max(combined@C)/cap)
            price=(0.,.125,1.)[(a//3)%3]
            u,lim,_=compile_table(y,cap,price,width)
            bl,bj=brute(y,cap,1<<width,price)
            require(abs(bl-lim['late'])<2e-15 and abs(bj-lim['joint'])<2e-15,'exhaustive')
            for name,table in u.items():
                require(abs(evaluate(table,y,price,1<<width,n,m)-lim[name])<3e-15,'bound')
            count+=1
    # Three simultaneous round-ups push a legal action above its hard cap.
    example=np.array([.375,.375,.375,.5,0.,0.,0.,0.])
    require(C@example[:4]<=16,'example input')
    _,_,bad=compile_table(example,16,1.,1)
    require(bad==1,'nearest overflow')
    empty=(0,0,0,0)
    require(reserve(debit,empty,(UNIT,UNIT,UNIT,UNIT),LIMIT) is None,'whole step')
    require(reserve(debit,empty,(0,0,0,UNIT),16*UNIT)==((0,0,0,UNIT),0),'budget')
    require(reserve(debit,empty,(-1,0,0,0),0) is None,'signed')
    require(reserve(debit,empty,(0,0,0,2**32),0) is None,'width')
    require(debit(3,UNIT,2**32-1,LIMIT)==REFUSE,'wrapping')
    print(count,'exhaustive trees, hard cap and atomicity OK')


if __name__=='__main__':
    test()
