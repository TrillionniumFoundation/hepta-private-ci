"""Exercise locks, directional bounds and floor hierarchy using a synthetic panel."""
import numpy as np
from test_forward import create
from guard_opt import Guard,FLOORS,LOCKS,TOL,require
from resource_opt import C,aggregate


def test():
    q,w,_,g,d=create()
    y=np.arange(len(w))%5
    ref=np.full(8,.16)
    rng=np.random.default_rng(943)
    worst=0.
    checks=0
    for tied in (False,True):
        values={}
        for lock in LOCKS:
            for floor in FLOORS:
                t=Guard(q,w,g,y,ref,tied,lock,floor)
                x,row=t.fit()
                e,b=np.moveaxis(t.map@x,2,0)
                use=(e+b)@C
                if tied:
                    require(np.array_equal(e,np.broadcast_to(e[0],e.shape)),'early')
                if lock!='open':
                    require(np.array_equal(e,np.broadcast_to(ref[:4],e.shape)),'early lock')
                for i in range(4):
                    if lock in ('text','other') and ((lock=='text')!=(i==0)):
                        require(np.all(b[:,i]==ref[4+i]),'late lock')
                require((e+b<=1.+TOL).all() and use.max()<=15+TOL and
                        w@use<=(ref[:4]+ref[4:])@C+TOL,'use')

                def measure(a,b):
                    r=d[:,:,2]+d[:,:,0]*a[:,:,None]+d[:,:,1]*b[:,:,None]
                    return 1.-np.square(r).mean(2)

                v=measure(e,b)
                change=v-measure(np.broadcast_to(ref[:4],e.shape),np.broadcast_to(ref[4:],b.shape))
                if floor!='free':
                    require((w@change>=-TOL).all(),'average')
                if floor=='person':
                    for j in np.unique(y):
                        wt=w*(y==j)
                        require((wt@change/wt.sum()>=-TOL).all(),'people')
                score=v.sum(1)/8+v.min(1)/2-(1.+use/16)/256
                require(abs(row['value']-aggregate(score,w,1.)[0])<1.e-12,'value')
                for _ in range(4):
                    u=(t.anchor+x)/2
                    gap,_,value=t.support(u)
                    require(value+gap>=row['value']-TOL,'upper')
                    candidate=t.repair(rng.random(t.d))
                    require(t.assess(candidate)[0]<=value+gap+1e-8,'comparison')
                    checks+=1
                values[lock,floor]=row['value']
                worst=max(worst,row['gap'])
            require(values[lock,'free']+TOL>=values[lock,'mean']>=values[lock,'person']-TOL,'nested')
        for floor in FLOORS:
            require(values['open',floor]+TOL>=values['fixed',floor]>=
                    max(values['text',floor],values['other',floor])-TOL,'controls')
    require(worst<1.e-8,'gap')
    return checks,worst


if __name__=='__main__':
    print(test())
