"""Independent branch tests. Kept separate from the frozen 128-atom comparison."""
import os
for name in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[name]='1'
from pathlib import Path
import sys,json
from fractions import Fraction as F
from hashlib import sha256
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import numpy as np
import decoder_hcsn as m
import decoder_guard as g
import decoder_factor as f


def dense_image():
    x,n=m.digits()['protected']
    # Separate parent for a dense, nonempty last layer. No specially empty key column.
    p=m.parameters('image')
    p['d1']=m.matrix(64,128,21,128)
    p['b1']=m.matrix(1,64,22,128)[0]
    p['w'][:,0]=1/1024
    W,b=p['w'],p['b']
    H=m.encode('image',x[:9],n[:9],p)
    z=H@W.T+b
    g.need(not np.any(np.all(W==0,axis=0)) and not np.any(np.all(H[:8]==0,axis=0)),'occupied')
    edit,cert=f.patch(H[:8],H[8:],z[8:],x[8:9],n[8:9],'image')
    if edit is None:return cert
    updated=f.apply(H,z,edit)
    g.need(z[:8].tobytes()==updated[:8].tobytes(),'factor drift')
    old=(m.sigmoid(z[8])-x[8])**2
    new=(m.sigmoid(updated[8])-x[8])**2
    bound=cert.pop('gain')[0]
    g.need(np.all(new<=old) and float((old-new).mean())+1e-14>=float(bound),'cell certificate')
    v=np.array([float(F(i,1<<edit['exponent'])) for i in edit['numerator']])
    J=np.outer(np.asarray(edit['d'])/g.R,v)
    dense=H@(W+J[:,:64]).T+(b+J[:,64])
    return dict(patch=edit,cert=cert,old_keys=8,
             split_old_exact=z[:8].tobytes()==updated[:8].tobytes(),
             dense_drifting_old_preactivations=int((dense[:8]!=z[:8]).sum()),
             dense_max_pre_drift=float(np.abs(dense[:8]-z[:8]).max()),
             dense_drifting_old_outputs=int((m.sigmoid(dense[:8])!=m.sigmoid(z[:8])).sum()),
             mse_before=float(old.mean()),mse_after=float(new.mean()),mse_lower=float(bound))


def rank():
    bank=np.vstack([np.zeros((1,64)),np.eye(64)])
    result={}
    for name,x,anchor in [('full',bank,bank[0]),('in_span',bank[:8],bank[1])]:
        try:f.direction(x,anchor)
        except ValueError as ex:result[name]=str(ex)
        else:raise AssertionError(name)
    # Every admissible rank and multiple dependent old rows. Deterministic dense dyadics.
    rng=np.random.default_rng(9667)
    bank=rng.integers(-64,65,(66,64)).astype(float)/64
    maxsize=0
    for k in range(1,65):
        old=np.vstack([bank[:k],bank[:k]])
        n,s,r=f.direction(old,bank[k])
        g.need(r==k and not np.any(f.key(old,n,s)) and f.key(bank[k:k+1],n,s)[0]!=0,'rank')
        maxsize=max(maxsize,s)
    result.update(ranks=64,max_exponent=maxsize)
    return result


def endpoints():
    # Query both independent preactivation error endpoints and both key roundings.
    report={}
    for mode in ('image','speech'):
        act=m.sigmoid if mode=='image' else np.tanh
        for rule in ('convex','outer'):
            B=float(g.domain(mode,rule).radius)
            z0=np.linspace(-B+.002,B-.002,43)
            y0=np.linspace(0 if mode=='image' else -1,1,37)
            z,y=np.meshgrid(z0,y0)
            z,y=z.reshape(1,-1),y.reshape(1,-1)
            total=steps=0
            for key in (-.412345678,.250000001):
                for eps in (4,1024,16384):
                    n=[z.shape[1]]
                    D,status=g.propose(mode,z,[key],y,n,rule,eps)
                    if status!='commit':continue
                    c=g.verify(mode,z,[key],y,n,D,rule,eps)
                    lower=float(c['gain'][0])
                    s=np.rint(z*g.Q)/g.Q
                    for a in (-eps/g.Q,eps/g.Q):
                        for b in (-eps/g.Q,eps/g.Q):
                            for k in (np.floor(key*g.Q)/g.Q,np.ceil(key*g.Q)/g.Q):
                                old=act(s+a)
                                new=act(s+b+k*D/g.R)
                                new[:,D==0]=old[:,D==0]
                                diff=(old-y)**2-(new-y)**2
                                g.need(np.all(diff>=-2e-15) and diff.mean()>=lower-2e-15,'corner')
                                total+=int((D!=0).sum())
                                steps+=1
            report[mode+'_'+rule]=dict(corners=steps,checked_modified_cells=total)
    return report


def main():
    return dict(script=sha256(Path(__file__).read_bytes()).hexdigest(),
          module=sha256((ROOT/'decoder_factor.py').read_bytes()).hexdigest(),
          rank=rank(),dense=dense_image(),interval=endpoints(),service_actions=0)


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1))
