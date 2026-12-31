"""Secondary decomposition of HCSN history with the original deployed weights.
No labels, fitting, selection or threshold changes. Use only after predicting.
"""
from pathlib import Path
import json,sys
import numpy as np
import rhythm as r
import digit_listener as dl
from waveform import pin,need
import record,sources


def split(x,cfg):
    dt=cfg['dt']
    m=cfg['mix'][2]
    need(cfg['mix']==[1.,0.,.25])
    state=r.expose(x,dt=dt,strength=cfg['power'])
    reset=r.expose(x,'reset',dt,cfg['power'])
    mode=r.stem.ThetaMemory(backend='f64')
    decay=np.exp(-mode.rates*dt)
    w=mode.weights
    g=(1-decay)@w
    rho=np.exp(-.75*dt)
    base=reset[...,0]+m*reset[...,2]
    full=state[...,0]+m*state[...,2]
    # Readiness A is the only previous-event term left in the de-leaked B innovation.
    A=(state[...,0]-reset[...,0])*(1+.75*m*g)
    B=np.zeros_like(A)
    Q=np.zeros_like(A)
    boundary=np.zeros_like(A[:,:,0])
    bank=np.zeros((*boundary.shape,len(decay)))
    for t in range(8):
        B[:,:,t]=.75*m*rho*g*boundary
        Q[:,:,t]=.75*m*((bank*decay)@w)
        boundary=state[:,:,t,:,0]+rho*boundary
        bank=bank*decay+boundary[...,None]*(1-decay)
    err=float(abs(full-(base+A+B+Q)).max())
    need(err<5.e-14)
    return full,base,A,B,Q,err


def inspect(waves,expected):
    h=dl.Listener()
    cfg=h.cfg
    x,ok=record.ablate.common([r.analyse(w)for w in waves],waves,cfg)
    full,base,A,B,Q,err=split(x,cfg)
    span=cfg['span']
    active=lambda z: z[:,2-span:3+span]
    v=r.vectors(full,span)
    z,d,_=dl.status_score(v,cfg,h.weights,ok)
    # compare numerically as array layout can change reduction order
    z0,d0,_=h.score(waves)
    need(pin(z0.astype('<f8').tobytes())==expected)
    need(abs(z0-z).max()<1.e-11 and np.array_equal(d,d0))
    details={}
    for name,part in [('all',full-base),('ready',A),('boundary',B),('theta',Q)]:
        alt=r.vectors(full-part,span)
        z1,d1,_=dl.status_score(alt,cfg,h.weights,ok)
        details[name]=dict(relative=float(np.linalg.norm(active(part))/np.linalg.norm(active(full))),
             mean_displacement=float(np.linalg.norm(v-alt,axis=1).mean()),
             max_displacement=float(np.linalg.norm(v-alt,axis=1).max()),
             changed_top=int(np.sum(z1.argmax(1)!=z.argmax(1))),changed_interface=int(np.sum(d1!=d)))
    return dict(identity_error=err,parts=details)


def run(fresh,dest):
    sources.verify()
    frozen=json.loads((dest/'PREDICT.json').read_bytes())
    waves,_,source=record.gather(fresh)
    need(all(source[k]==frozen[k]for k in source))
    return {task:inspect(inputs,frozen['signatures'][task+'_native__z'])
            for task,inputs in [('clean',waves),('noise',record.noise(waves))]}


if __name__=='__main__':
    print(json.dumps(run(*(Path(x) for x in sys.argv[1:])),sort_keys=True,indent=1))
