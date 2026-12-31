"""Executable stream for a guarded terminal decision. No trajectory length preannouncement."""
import numpy as np
from clock_guard import Live,native_cells,NativeAffineStep,batch,KEYS,reopen
from mass_live import MassLive,Engine,PROGRAM
from hcsn.clock_organ_20261230.model import ExpertGate,weights,margin
SEAL2='ef4e1013560015bc7fc09e8d150529f1571afa652b2c57aab3e216a356c2c9d9'
def integrate(hcsn,act,law,c):
    a=1 if hcsn>0 else -1
    agree=bool(np.all(a*act[:,1]>0))
    fee=c['same_cost']+int(agree)*c['agree_cost']
    numerator,total=law.terminal()
    same=numerator if a==1 else total-numerator
    flip=c['unit']*(total-2*same)>fee*same
    if isinstance(law,MassLive):
        ok=law.component0(a)>=0
        if (law.compare(a,lam=fee,den=c['unit'])>0)!=flip:raise ValueError('comparison')
    else:ok=bool(a*(law.p[0]-law.m[0])<=0)
    return dict(parent=float(hcsn),edited=(-a if flip and ok else a),
                fee=fee,profitable=bool(flip),static_ok=ok)
def consume(x,cells,c,native=None,engine=None):
    if np.iscomplexobj(x)or x.ndim!=1 or len(x)not in (32,96)or not np.isin(x,[-1,1]).all():
        raise ValueError('input')
    if list(cells)!=['fast','slow']:raise ValueError('cells')
    states=[m.initial()for m in cells.values()]
    old=np.zeros(2)
    gate=ExpertGate()
    law=Live()if engine is None else MassLive(engine)
    obs=np.zeros(32)
    for j in range(len(x)+1):
        if j<len(x):
            fc=gate.forecast(old);obs[0]=x[j]
        else:obs[0]=0.
        ports=[]
        for k,m in enumerate(cells.values()):
            y,states[k],_=m.step(obs,states[k],native=native)
            ports.append(y[22:24]);old[k]=margin(y)
        if j<len(x):
            gate.observe(fc,int(obs[0]))
            law.feed(int(obs[0]))
    act=np.stack(ports)
    if not np.array_equal(act[:,0],old):raise ValueError('ports')
    raw=law.pack()
    entry=integrate(weights(gate.log_weights)[:2]@act[:,0],act,law,c)
    return entry,act,states,raw
def compare(xs,cells,c,native_directory,engine):
    native=NativeAffineStep(native_directory)
    hc=native_cells(cells);delta={};count=0;calls=0;changes=0
    a0,s0=engine.calls,engine.steps
    def check(name,left,right):
        m=float(np.max(abs(left-right)))
        if not np.isfinite(m) or m>1e-10:raise ValueError(name)
        delta[name]=max(delta.get(name,0.),m)
    for x in xs:
        pred,ports,v=batch(x,cells,c)
        for i,row in enumerate(x):
            p,a,b,raw=consume(row,cells,c)
            ph,ah,bh,rh=consume(row,hc,c,native,engine)
            if p!=ph or raw!=rh:raise ValueError('integer or serial mismatch')
            check('act',a,ports[i]);check('act_native',a,ah)
            check('parent',p['parent'],pred['parent'][i])
            if ((p['parent']>0)!=(pred['parent'][i]>0)or p['edited']!=pred['edited'][i]):
                raise ValueError('decision')
            for k,(u,h)in enumerate(zip(b,bh)):
                for name,key in [('boundary','b'),('ready','a'),('memory','memory')]:
                    check(name+'_native',getattr(u,name),getattr(h,name))
                    check(name,getattr(u,name).reshape(-1),v[key][i,k])
            count+=1;calls+=2*(len(row)+1);changes+=int((p['edited']>0)!=(p['parent']>0))
    return dict(episodes=count,changed=changes,calls_per_backend=calls,native_scalar_calls=native.calls,
        integer_program=PROGRAM,hia_calls=engine.calls-a0,hia_steps=engine.steps-s0,
        max_abs=delta,sign_mismatch=0,integer_state_mismatch=0)
