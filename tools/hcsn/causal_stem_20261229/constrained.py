"""Post-hoc norm constrained ACT solve. No relaxation of target or radius."""
import argparse
import json
import tempfile
from pathlib import Path
import numpy as np
from locality import suite, assess
from native import Native
from stem import Stem, check, digest


class Region:
    """Minimize ||X D||^2/n + lambda ||D||^2 with B D = R, ||D|| <= 1.

    D has shape [width + 1, outputs]. The full ambient null projector is never built.
    """
    def __init__(self,h,k,x,delta):
        b = np.vstack((h,k)).astype('d')
        rhs = np.vstack((delta, np.zeros((len(k),4))))
        u,s,vt = np.linalg.svd(b,full_matrices=False)
        rank = int((s>1e-10*s[0]).sum())
        vr = vt[:rank]
        self.base = vr.T @ ((u[:,:rank].T @ rhs)/s[:rank,None])
        check(abs(b@self.base-rhs).max()<1e-8,'inconsistent constraints')
        self.minimum = float(np.linalg.norm(self.base))
        self.b, self.rhs = b, rhs
        ctx = x.astype('d')/np.sqrt(len(x))
        projected = ctx-(ctx@vr.T)@vr
        u,s,vt = np.linalg.svd(projected,full_matrices=False)
        self.left = u.T@(ctx@self.base)
        self.s, self.vt = s, vt-(vt@vr.T)@vr
        self.ctx = ctx

    def solve(self,w,gamma):
        check(np.isfinite(gamma) and gamma>=0,'penalty')
        def propose(scale):
            if not scale:
                return self.base
            ratio = self.s/(self.s**2+1/scale)
            return self.base-self.vt.T@(ratio[:,None]*self.left)
        def size(scale):
            return float(np.linalg.norm(propose(scale)))
        diag = dict(minimum=self.minimum, unconstrained=size(gamma), requested=gamma)
        if self.minimum>1:
            return w.copy(), dict(**diag,admitted=False,reason='minimum exceeds radius')
        scale = gamma
        if size(gamma)>1-1e-5:
            lo,hi = 0.,float(gamma)
            for _ in range(50):
                mid = (lo+hi)/2
                if size(mid)>1-1e-5:
                    hi = mid
                else:
                    lo = mid
            scale = lo
        delta = propose(scale)
        candidate = (w.astype('d')+delta.T).astype('f')
        change = (candidate.astype('d')-w).T
        actual = float(np.linalg.norm(change))
        b = self.b.astype('f')
        error = float(abs(b@candidate.T-b@w.T-self.rhs).max())
        if actual > 1 or error>2e-5 or not np.isfinite(candidate).all():
            return w.copy(), dict(**diag,admitted=False,reason='stored profile')
        return candidate,dict(**diag,admitted=True,actual=actual,
                effective=scale, residual=error, energy=float(np.linalg.norm(self.ctx@change)**2))


def experiment(root,op):
    model=Stem.load(root/'weights.npz')
    with np.load(root/'act_heads.npz',allow_pickle=False) as w:
        a, b = w['M0'],w['M1']
    check(np.array_equal(a,model.head[20:24]),'M0 binding')
    with (root/'locality.json').open() as f:
        old=json.load(f)
    check(old['parent']==digest(a),'parent')
    first=suite(1)[:4]
    second=suite(2)
    # Extra third-generation transfer test on fresh inputs and alternative 2.
    third=suite(3)
    keys,_=model.run(np.concatenate((first,second,third)),native=op)
    h1,h2,h3=np.split(keys,[4,48])
    previous=np.vstack((h1[0,:4],h1[1:4].reshape(-1,model.d+1)))
    report={}
    patches={}
    for label,events,h,col in [('repaired',second,h2,1),('transfer',third,h3,2)]:
        k=np.vstack((h[1:4].reshape(-1,model.d+1),previous))
        delta=np.zeros((4,4))
        delta[:,col]=-.12
        region=Region(h[0,:4],k,h[4:16].reshape(-1,model.d+1),delta)
        grid={}
        for mi,w in enumerate((a,b)):
            for ai,penalty in enumerate((0,old['chosen'])):
                p,stats=region.solve(w,penalty)
                metrics=assess(w,p,h,events,delta)
                prior=float(abs(h1[0,:4]@p.T-h1[0,:4]@w.T).max())
                scores=abs(h[24:40]@p.T-h[24:40]@a.T)
                cell=f'M{mi}A{ai}'
                grid[cell]=dict(**stats,**metrics,prior_max=prior,sha256=digest(p),
                                 total_drift_from_original=float(scores.mean()))
                patches[label+'_'+cell]=p
        report[label]=grid
    with (root/'constrained_heads.npz').open('xb') as f:
        np.savez_compressed(f,**patches)
    return dict(**report,native=op.report,scope='post-hoc repair and synthetic transfer from M1')


if __name__ == '__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('paths',nargs='+',type=Path)
    for root in ap.parse_args().paths:
        with tempfile.TemporaryDirectory() as d:
            result=experiment(root,Native(d))
        with (root/'constrained.json').open('x') as f:
            json.dump(result,f,indent=2,allow_nan=False)
        print(root,[(k,r['admitted'],r['evaluation']) for k,r in result['repaired'].items()],flush=True)
