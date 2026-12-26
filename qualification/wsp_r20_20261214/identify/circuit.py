"""Endpoint swaps, multi-affine path enclosure, no external communication."""
import os
for token in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','BLIS_NUM_THREADS'):os.environ[token]='1'
import sys, itertools, json
from pathlib import Path
import numpy as np
from scipy.special import softmax
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here.parents[1]/'wsp_joint_20261214'/'price'),str(here.parent/'utility')]
from price import DIGESTS,Archive,parse,sha,gelu,effective,Pairs
import law,replay

CUBE=list(itertools.product([0,1],repeat=4))
TREAT=list(itertools.product([0,1],repeat=3))
FACTORS=('1.A','1.B','3.A','3.B')

def load(path):
    src=path/'WSP12'/'review'/'source'
    a=Archive(src)
    d=law.load(path/'R13'/'control'/'sample.npz')
    ix=d['Y_ix']
    assert len(ix)==348 and np.array_equal(a.day,d['Y_t'][ix]//law.DAY)
    assert np.array_equal(a.alpha,d['alpha']) and np.max(abs(a.beta-d['beta']))<1.e-14
    np.testing.assert_allclose(a.z0,d['Y_z'],atol=1e-6,rtol=0)
    assert np.isin(a.y,[-1,0,1,2,3,4,5,6]).all()
    assert np.sum(a.day<a.days[2])==79
    return a,d

def cube(a):
    z=[];pre=[];out=[];digests=[]
    for bits in CUBE:
        image=bytearray(a.raw)
        try:
            for name,current in zip(FACTORS,bits):
                image[a.spans[name]]=(a.par,a.cur)[current][name].astype('<f4').tobytes()
            digests.append(sha(image))
            obj,spans=parse(image)
            assert spans==a.spans
            h=effective(obj,1)
            l=effective(obj,3)[0]
            pre.append(a.S+a.Z@(h-a.P).T)
            out.append(a.w+l-a.p)
            hidden=a.H.copy()
            hidden[:,:,:4]=gelu(pre[-1])
            z.append(hidden@out[-1]+a.bias)
        finally:
            for name in FACTORS:
                image[a.spans[name]]=a.raw[a.spans[name]]
            assert image==a.raw and sha(image)==DIGESTS['latest.safetensors']
    assert len(set(digests))==16 and digests[-1]==DIGESTS['latest.safetensors']
    z=np.stack(z)
    np.testing.assert_allclose(z[[0,-1]],np.stack([a.zp,a.z0]),atol=1e-13,rtol=0)
    return z,np.stack(pre),np.stack(out),digests

def enclosure(a,pre,out):
    # Independent linear interpolation in four raw A/B coordinates.
    # Bound GELU's tensor-product interpolation defect from its two hidden axes.
    grid=pre.reshape((2,2,2,2)+pre.shape[1:])[:,:,0,0]
    da=np.max(abs(grid[1]-grid[0]),axis=0)
    db=np.max(abs(grid[:,1]-grid[:,0]),axis=0)
    oi=np.max(abs(out),axis=0)
    curvature=(.798/8)*(da**2+db**2)@oi[:4]
    # Rounding to nearest binary32 of the ideal factor interpolants.
    def error(layer):
        def terms(name):
            m=np.maximum(abs(a.par[name]),abs(a.cur[name]))
            return m,m*2**-24+2**-150
        A,u=terms(str(layer)+'.A')
        B,v=terms(str(layer)+'.B')
        return (B+v)@u+v@A
    ey=abs(a.Z)@error(1).T
    er=error(3)[0]
    ah=np.abs(a.H)
    ah[:,:,:4]=np.max(abs(pre),axis=0)
    rounding=1.13*ey@(oi+er)[:4]+ah@er
    # Additional independent logit perturbation, unrelated to factor rounding.
    return curvature,rounding,curvature+rounding+1e-6

def run(d,z,k,q):
    # Shape (versions, states, 7). Evaluate both nonempty budgets.
    v=q*law.G*d['V'][d['Y_ix']%4]
    alpha=d['alpha'] if k else 1.
    beta=k*d['beta']
    cf=[np.broadcast_to(v[:,1:,None],(len(v),2,7))]
    for r in (1,-1):
        u=(r*d['M']-(d['Y_cost']+.1)[:,None,None]+v[:,:2,None]).clip(-4,4)
        cf.append(u*alpha+(beta*u).sum(2,keepdims=True))
    cf=np.stack(cf,axis=2)
    p=softmax(z,axis=-1)
    adv=np.einsum('vij,ibaj->viba',p,cf)
    tab=adv.argmax(3)
    actions=np.zeros((len(z),360),int)
    rights=np.empty((len(z),len(v)),int)
    for i,slot in enumerate(d['Y_ix']):
        b=2-np.abs(actions[:,slot-slot%4:slot]).sum(1)
        rights[:,i]=b
        actions[:,slot]=np.where(b>0,np.array([0,1,-1])[tab[np.arange(len(z)),i,b-1]],0)
    return cf,tab,rights,actions,beta+alpha*p

def prove(z,eps,cf,tab,rights,act):
    # Compute a lower bound on every pairwise margin of the winning action.
    assert np.all(act==act[0])
    rows=np.arange(len(z[0]))[:,None]
    w=tab[0]
    c=cf[rows,np.arange(2)[None,:],w][:,:,None,:]-cf
    # Subtract a common, fixed logit per row for stability.
    zz=z-z.max((0,2))[None,:,None]
    x=np.exp(zz)
    ymin=np.min(np.einsum('vij,ibaj->viba',x,c),axis=0)
    envelope=x.max(0)
    pen=np.expm1(eps)
    below=envelope*(pen+np.ptp(z,axis=0)**2/8)
    above=envelope*pen
    numerator=ymin-np.einsum('ij,ibaj->iba',above,(-c).clip(0))-np.einsum('ij,ibaj->iba',below,c.clip(0))
    bound=numerator/np.sum(envelope*(1+pen),axis=1)[:,None,None]
    bound[rows,np.arange(2)[None,:],w]=np.inf
    safe=bound.min(2)
    seen=rights[0,:,None]==np.array([1,2])
    assert (safe[seen]>1e-10).all()
    flip=np.ptp(tab,axis=0)>0
    assert not (flip&seen).any()
    return dict(reached=int(seen.sum()),changed_unreached=int(flip.sum()),
                undecided=int((safe<=1e-10).sum()),min_reached=float(safe[seen].min()),
                min_all=(float(safe.min()) if safe.min()>0 else None),acts=int(np.count_nonzero(act[0])))

def study(path):
    a,d=load(path)
    z,pre,out,digests=cube(a)
    cur,rnd,eps=enclosure(a,pre,out)
    ans=dict(input_hashes={**DIGESTS,'sample.npz':law.ARCHIVE},corners=digests,
             curvature_max=float(cur.max()),factor_error=float(rnd.max()),
             error_ceiling=float(eps.max()),cases={})
    acts=[];pred=[]
    for s,k,q in TREAT:
        scores=z if s else np.broadcast_to(z[:,:79].mean(1,keepdims=True),z.shape)
        err=eps if s else np.broadcast_to(eps[:79].mean(0),eps.shape)
        cf,tab,rights,act,p=run(d,scores,k,q)
        info=prove(scores,err,cf,tab,rights,act)
        # Verify endpoint implementation against independent replay using the same frozen data.
        for i in (0,-1):
            par=law.panel({**d,'Y_z':scores[i],'beta':d['beta']*k,
                           'alpha':d['alpha'] if k else 1.,'V':d['V']*q},'Y')
            day=par.t//law.DAY
            u=np.concatenate([law.decide(par,np.where(day==s_)[0],None,'v8') for s_ in np.unique(day)])
            assert np.array_equal(act[i],u)
        ans['cases'][f'{s}{k}{q}']=info
        acts.append(act[0])
        pred.append(p)
    acts=np.array(acts)
    assert np.array_equal(acts[-1],np.concatenate([law.decide(law.panel(d,'Y'),r,None,'v8') for r in np.arange(360).reshape(-1,40)]))
    return ans,a,d,acts,np.array(pred)

if __name__=='__main__':
    if not __debug__:raise SystemExit('need assertions')
    print(json.dumps(study(Path(sys.argv[1]))[0],indent=2,allow_nan=False))
