"""Profile a recoverable, actually materialized boundary packet and a fused readout."""
import argparse
import json
from pathlib import Path
from time import perf_counter
import numpy as np
from sport import PriceTable,Wire,packet,moments
from har import event
from simplex import linear_discriminant
from scipy.special import expit


def timing(f,n=5):
    out=f()
    times=[]
    for _ in range(n):
        t=perf_counter();out=f();times.append(perf_counter()-t)
    return out,float(np.median(times))


class FastWire:
    def __init__(self,wire):
        self.wire=wire
        self.grid=wire.table.grid
        self.lookup=event(wire.coord[:,None]+wire.repeats*wire.reset,wire.active)[0]
        self.slopes=np.diff(wire.coord)/np.diff(self.grid)
        self.spacing=self.grid[1]-self.grid[0]
        assert np.max(abs(np.diff(self.grid)-self.spacing))<1e-15
    def coordinate(self,x):
        k=np.clip((x/self.spacing).astype(np.int64),0,len(self.grid)-2)
        return self.wire.coord[k]+(x-self.grid[k])*self.slopes[k],self.slopes[k]
    def g(self,u):
        x=np.expm1(u);z,slope=self.coordinate(x)
        p,dp=event(z,.8)
        c=.92+.08*p
        return np.log(c),.08*dp*slope*(1+x)/c
    def inverse(self,p):
        shape=p.shape
        p=p.reshape(-1,4)
        x=np.stack([np.interp(p[:,j],self.lookup[::-1,j],self.grid[::-1]) for j in range(4)],axis=-1)
        for _ in range(2):
            z,dz=self.coordinate(x)
            pr,dp=event(z+self.wire.repeats*self.wire.reset,self.wire.active)
            x=np.clip(x-(pr-p)/(dp*dz),0,1.8)
        v=np.log1p(x)
        lo,hi=np.log1p([.04,.76]);u=np.clip(v,lo,hi)
        for _ in range(4):
            g,d=self.g(u)
            r=np.roll(u,-1,axis=-1)-g-v
            t0=-(d[:,3]*d[:,2]*d[:,1]*r[:,0]+d[:,3]*d[:,2]*r[:,1]+d[:,3]*r[:,2]+r[:,3])/(1-d.prod(1))
            t1=d[:,0]*t0-r[:,0];t2=d[:,1]*t1-r[:,1];t3=d[:,2]*t2-r[:,2]
            u=np.clip(u+np.stack([t0,t1,t2,t3],axis=1),lo,hi)
        error=np.max(abs(np.roll(u,-1,axis=1)-self.g(u)[0]-v),axis=1)
        bad=error>1e-11
        out=np.expm1(u)
        if np.any(bad):
            out[bad]=self.wire.inverse(p[bad])[0]
        return out.reshape(shape),int(np.sum(bad))


def main():
    ap=argparse.ArgumentParser();ap.add_argument('root',type=Path);ap.add_argument('price',type=Path)
    a=ap.parse_args();root=a.root
    dat=np.load(root/'panels.npz');X=dat['X'];sub=dat['subject'];Y=dat['y']
    wire=Wire(PriceTable(a.price.read_bytes()),True);fast,compile_time=timing(lambda:FastWire(wire))
    q,_=np.linalg.qr(np.random.default_rng(81306).normal(size=(72,19)),mode='reduced')
    C=(np.eye(19)-np.ones((19,19))/19)@q.T
    rows={}
    for fold in range(4):
        mask=np.isin(sub,[2*fold+1,2*fold+2]);mu,sd=moments(X[~mask])
        A=np.c_[np.clip((X-mu)/sd,-6,6),np.ones(len(X))];ate=A[mask]
        for name,U in [('ridge',np.load(root/f'weights_{fold}.npz')['raw']),
                       ('oas',linear_discriminant(A[~mask,:-1],Y[~mask])[0])]:
            W=U@C;alpha=4/np.max(abs(W[:-1]).sum(0)*6+abs(W[-1]));W*=alpha
            F=W@C.T/alpha
            ref,arithmetic=timing(lambda:ate@U)
            fused,fusetime=timing(lambda:ate@F)
            payload,forward=timing(lambda:packet(wire,ate@W).reshape(-1,18,4))
            def read(f):
                glob,n=f(payload)
                logit=np.log((glob-.04)/(.76-glob)).reshape(-1,72)
                return logit@C.T/alpha,glob,n
            (slow,slowmargin,_),slowtime=timing(lambda:read(wire.inverse))
            (recover,margin,bad),fasttime=timing(lambda:read(fast.inverse))
            expected=(.04+.72*expit(ate@W)).reshape(margin.shape)
            err=np.max(abs(expected-margin))
            disagreements=int(np.sum(ref.argmax(1)!=recover.argmax(1)))
            assert err<1e-7 and disagreements==0 and np.array_equal(fused.argmax(1),ref.argmax(1))
            rows[f'{name}_{fold}']=dict(fast_margin_error=float(err),slow_margin_error=float(np.max(abs(slowmargin-expected))),
                        max_class_pair_error=float(np.ptp(recover-(ref-ref.mean(1,keepdims=True)),axis=1).max()),disagreements=disagreements,
                        fallback_groups=bad,groups=payload.size//4,plain_s=arithmetic,fused_s=fusetime,forward_s=forward,
                        slow_read_s=slowtime,fast_read_s=fasttime,
                        slow_over_fast=slowtime/fasttime,materialized_over_plain=(forward+fasttime)/arithmetic)
    res=dict(fast_compile_seconds=compile_time,folds=rows)
    res['summary']={name:{k:float(np.median([rows[f'{name}_{f}'][k] for f in range(4)])) for k in ('plain_s','fused_s','forward_s','slow_read_s','fast_read_s','slow_over_fast','materialized_over_plain')} for name in ('ridge','oas')}
    (root/'fast_inverse.json').write_text(json.dumps(res,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
