"""Small, irregular histories. Enumerate every policy independently of the compressed backups."""
from itertools import product
from types import SimpleNamespace as S
import numpy as np

from optional_motion import Price, CLOCKS,RISKS,BASE,U,V,require,frontier


def slow(s,y,w,risk,clock,pay,route,cost):
    paid=pay[s.g[2]]
    use=paid & route[s.r[2]]
    realized=y[use.astype(int),0,np.arange(len(w))].copy()
    realized[paid,2:]-=cost
    b=.15+.6*s.bit if risk=="recursive" else np.full_like(s.bit,BASE)
    v=realized[:,3]
    for t in range(3,-1,-1):
        if t>=2:
            refined=(clock=="refined")|(paid & ((t==3)or(clock=="commit")))
            g=np.where(refined,-1-s.r[t],s.g[t])
        else:
            g=s.g[t]
        z=(U(realized[:,t],b[:,t])+(3-t)*U(v,b[:,t]))/(4-t)
        for i in np.unique(g):
            ix=g==i
            if w[ix].sum():
                v[ix]=V(np.average(z[ix],weights=w[ix]),b[ix,t])
    return V(np.average(U(v,BASE),weights=w),BASE)


def example():
    z=np.zeros(2,int)
    a=np.arange(2)
    s=S(g=[z,z,z,z],r=[z,z,a,a],bit=np.tile([0.,0.,1.,0.],(2,1)))
    y=np.full((2,1,2,4),.6)
    y[:,:,:,3]=[-.4,1.]
    p=Price(s,y,np.full(2,.5),"recursive")
    gap={}
    for k in CLOCKS:
        h=p.fit(k,p.choices(0.))
        gap[k]=float((h["suppress"][2]-h["decline"][2])[0])
    require(gap["gate"]<-.01 and abs(gap["refined"])<1.e-12,"pure timing cost")
    return gap


def run():
    rng=np.random.default_rng(148)
    worst=0.
    tried=0
    for rep in range(16):
        n=9
        z=np.zeros(n,int)
        f=np.r_[np.arange(4),rng.integers(0,4,size=5)]
        g=f//2
        b=rng.integers(0,2,size=n)
        l=np.unique(g*2+b,return_inverse=True)[1]
        r=np.unique(f*2+b,return_inverse=True)[1]
        s=S(g=[z,z if rep%2 else g,g,l],r=[z,z if rep%2 else g,f,r],
            bit=np.stack([z,z if rep%2 else g,1-g,b],1).astype(float))
        w=rng.random(n)
        if rep%3==0:
            w[f==1]=0.
        w/=w.sum()
        y=rng.normal(.6,.65,(2,1,n,4))
        y[1,:,:,:2]=y[0,:,:,:2]
        cost=float(rep%4)/8
        for risk in RISKS:
            p=Price(s,y,w,risk)
            offers=p.choices(cost)
            for clock in CLOCKS:
                a=p.fit(clock,offers)
                opt=-np.inf
                forced=-np.inf
                for line in product((False,True),repeat=6):
                    pay,route=np.array(line[:2]),np.array(line[2:])
                    direct=slow(s,y,w,risk,clock,pay,route,cost)
                    val=p.reprice(clock,pay[None],route[None],offers)[0]
                    worst=max(worst,abs(val-direct))
                    tried+=1
                    opt=max(opt,direct)
                    if route.all():
                        forced=max(forced,direct)
                worst=max(worst,abs(a["optional"][2][0]-opt),abs(a["buy"][2][0]-forced))
                if rep in (1,2):
                    left,hi,_=frontier(p,clock,True)
                    require(np.all(left<=hi),"threshold")
    require(worst<2.e-12,"policy and value agreement")
    print(tried,worst,example())


if __name__=="__main__":
    run()
