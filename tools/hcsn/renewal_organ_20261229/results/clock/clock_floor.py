"""Development: conditional expected switching penalties, no realized labels needed for sizing."""
import numpy as np
from clock_draw import save,draw,rows
from clock_fast import vectors
from clock_bayes import inspect
from clock_sweep import metrics
def develop(d):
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
            packets.append(np.column_stack([anchor,costs,risk,shadow,quiet,impulse,target,group,m,t]))
    a,cost,risk,shadow,quiet,impulse,target,group,m0,m1,t0,t1=np.vstack(packets).T
    result={}
    gates=dict(flat=np.zeros_like(cost),quiet=quiet,impulse=1-impulse,
          pair=((m0*a>0)&(m1*a>0)),theta=((t0*a>0)&(t1*a>0)),
          rapid=((2*m0-t0)*a>0),slow=((2*m1-t1)*a>0))
    for rule,v in gates.items():
        runs=[]
        for r in [0,1,2,3,4,6,8,12,16]:
            for e in [0,1,2,4,8,16,32,64,128,256]:
                change=(risk>0)&(64*risk-r*(1+v)*cost+e*shadow>0)
                g=int((change*risk).sum()*1e3)/1e3
                damage=int((change*cost).sum()*1e3)/1e3
                quiet_gain=int((change*shadow).sum()*1e3)/1e3
                row=dict(r=r,e=e,gain=g,loss=damage,static_net=quiet_gain,
                   empirical=metrics(target,a,np.where(change,-a,a)),by_low=[int((change*(group==k)*(-target*a)).sum()) for k in (0,1)])
                runs.append(row)
        safe=[v for v in runs if v['static_net']>=0 and v['loss']<=len(a)*.018]
        chosen=max(safe,key=lambda z:(z['gain'],-z['loss']))if safe else None
        print(rule,chosen,flush=True)
        result[rule]=dict(chosen=chosen,runs=runs)
    save(d,'floor.json',result)
