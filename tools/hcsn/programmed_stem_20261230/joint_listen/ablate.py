"""Counterfactuals. No holdout labels enter fit or score."""
import numpy as np
import rhythm as r
import micro,quadric,compose,smallassign
import digit_listener as listen
from waveform import need,pin
from spoken import Spoken,eligible,decide
from features import fields
from quadratic import front,infer
from assign import rank

def common(spec,waves,cfg):
    seq=np.stack([r.drive(s,**cfg['spec'])for s in spec])
    ok=np.array([micro.screen(w,s,2.2,4)for w,s in zip(waves,spec)])
    return seq,ok


def variants(seq,cfg,spec):
    z=r.expose(seq,dt=cfg['dt'],strength=cfg['power'])
    mix=cfg['mix']
    span=cfg['span']
    x=r.vectors(z,span,mix)
    grid=np.stack([r.drive(s,**dict(cfg['spec'],dct=False))for s in spec])
    uniform=np.stack([r.drive(s,**dict(cfg['spec'],g=0.,anchor=0.))for s in spec])
    energy=np.zeros_like(seq)
    energy[:,:,:,-1]=seq[:,:,:,-1]
    static=np.broadcast_to(seq.mean(2,keepdims=True),seq.shape)
    return {'native':x,'plain':r.vectors(seq,span),'reset':listen.project(seq,cfg,'reset'),
            'no_theta':r.vectors(z,span,[*mix[:2],0.]),'one_scale':r.vectors(z,0,mix),
            'grid':listen.project(grid,cfg),'uniform':listen.project(uniform,cfg),
            'energy':listen.project(energy,cfg),'static':listen.project(static,cfg)}


class Checks:
    def __init__(self,page,waves,y):
        self.main=listen.Listener()
        self.small=listen.small()
        self.old=Spoken(page)
        self.cfg=cfg=self.main.cfg
        heads=listen.settings()
        kind=heads['main']['option'][-1]
        spec=[r.analyse(w)for w in waves]
        seq,_=common(spec,waves,cfg)
        v=variants(seq,cfg,spec)
        self.w={k:compose.fit(x,y,kind) for k,x in v.items()}
        need(np.array_equal(self.w['native'],self.main.weights))
        self.means=r.unit(np.stack([v['native'][y==i].mean(0) for i in range(10)]))
        sm=heads['small']
        self.mc=sm['config']
        reg=float(sm['option'][-1][3:])
        a=smallassign.front(spec,self.mc)
        self.sw,self.sb=smallassign.fit_linear(a,y,reg)
        raw=smallassign.packet(smallassign.header(**self.mc),self.sw,self.sb)
        need(raw==listen.payload('small'))
        self.signatures={k:pin(w.tobytes())for k,w in self.w.items()}
        self.signatures['means']=pin(self.means.astype('<f8').tobytes())
        self.signatures['small']=pin(raw)

    def compare(self,waves):
        cfg=self.cfg
        spec=[r.analyse(w)for w in waves]
        seq,ok=common(spec,waves,cfg)
        v=variants(seq,cfg,spec)
        pred={}
        for k,x in v.items():
            pred[k]=listen.status_score(x,cfg,self.w[k],ok)
        pred['native_mute']=listen.status_score(v['no_theta'],cfg,self.w['native'],ok)
        pred['native_plain']=listen.status_score(v['plain'],cfg,self.w['native'],ok)
        z=v['native']@self.means.T
        pred['mean']=z,micro.decision(z,.4,.1,ok),ok
        pred['small']=self.small.score(waves)
        a=smallassign.front(spec,self.mc)
        z=a@self.sw+self.sb
        pred['small_f64']=z,micro.decision(z,*self.small.cfg[7:9],ok),ok
        p=fields(self.old.ref,waves)
        zold=infer(front(p),self.old.weight)
        prev=eligible(waves,p)
        pred['old']=zold,np.where(prev,decide(zold),-1),prev
        pred['old_screen']=zold,np.where(ok,decide(zold),-1),ok
        return pred


def hia(seq,cfg,backend):
    # Call the retained HIA scalar operator through the repository's checked binding.
    u=seq.reshape(-1,8,16)
    step=cfg['dt']
    pair=cfg['power']*np.concatenate((u,-u))
    z,calls=r.stem.recurrent(pair,backend=backend,dt=step)
    a,b=np.split(z,2)
    boundary,ready,theta=np.split(a-b,3,axis=2)
    boundary[:,1:]-=np.exp(-.75*step)*boundary[:,:-1].copy()
    z=np.stack([boundary,ready,theta],axis=-1).reshape(*seq.shape,3)
    return r.vectors(z,cfg['span'],cfg['mix']),calls


def crosscheck(waves,head,expected):
    cfg=head.cfg
    seq,ok=common([r.analyse(w)for w in waves],waves,cfg)
    base=listen.project(seq,cfg)
    out={}
    for backend in ('hia','hia48'):
        parts=[]
        count=0
        for j in range(0,len(seq),64):
            a,calls=hia(seq[j:j+64],cfg,backend)
            parts.append(a)
            count+=calls
        x=np.concatenate(parts)
        z,d,_=listen.status_score(x,cfg,head.weights,ok)
        z0,d0,_=expected
        out[backend]=dict(calls=count,max_input=float(abs(x-base).max()),
                          max_score=float(abs(z-z0).max()),
                          changed_top=int(np.sum(z.argmax(1)!=z0.argmax(1))),
                          changed_candidate=int(np.sum(d!=d0)))
    return out
