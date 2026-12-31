"""Development: conditional expected switching penalties, no realized labels needed for sizing."""
import numpy as np
from clock_draw import save,draw,rows
from clock_fast import vectors
from clock_bayes import inspect
from clock_sweep import metrics
def trade(d):
    rng=np.random.default_rng(3248102758619)
    packets=[]
    for b in range(16):
        data=draw(rng,1024)
        for n in [32,96]:
            match,x=rows(data,n)
            p=inspect(x);v=vectors(x,bayes=False)
            m=v['margins']
            t=2*(v['memory'][:,:,0]-v['memory'][:,:,1])
            parent=v['hcsn_mix']
            anchor=np.where(parent>0,1,-1)
            mass=p['model_mass']
            same=np.where(anchor[:,None]>0,p['conditional'],1-p['conditional'])
            costs=(same*mass).sum(1)
            risk=1-2*costs
            shadow=mass[:,0]*(1-2*same[:,0])
            quiet=((m*anchor[:,None]>0)&(t*anchor[:,None]>0)).all(1)
            impulse=((m-t)*anchor[:,None]<0).any(1)
            target=np.column_stack([data[3][match],-data[3][match]]).ravel()
            group=data[0][match].repeat(2)
            packets.append(np.column_stack([anchor,costs,risk,shadow,quiet,impulse,target,group,m,t,x.sum(1)]))
    a,cost,risk,shadow,quiet,impulse,target,group,m0,m1,t0,t1,counts=np.vstack(packets).T
    result={}
    votes=(2*m0-t0)*a>0
    gates=dict(flat=np.zeros_like(cost),rapid=votes,both=votes&((2*m1-t1)*a>0))
    # A static component is tied exactly iff a row has the same count of both signs.
    for rule,v in gates.items():
        tests=[]
        for r in (2,4,6,8,12,16,24):
            for e in [0,256,1024,4096,16384,65536,262144,-1]:
                delta=64*risk-r*(1+v)*cost
                change=(risk>0)&((delta+e*shadow>0)if e>=0 else ((delta>0)&(a*counts<=0)))
                found=dict(r=r,e=e,expected_net=float(risk[change].sum()),expected_loss=float(cost[change].sum()),
                      weighted_static_gain=float(shadow[change].sum()),lost_static_positive_part=float(np.maximum(-shadow[change],0).sum()),
                      outcome=metrics(target,a,np.where(change,-a,a)),low_net=int((-a*target)[change&(group<2)].sum()))
                tests.append(found)
        result[rule]=tests
    save(d,'trade.json',result)
