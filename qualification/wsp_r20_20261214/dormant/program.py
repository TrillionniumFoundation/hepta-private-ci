"""Translate a dormant-unit intervention to the observed PRICE circuit.
Only the expanded cached graph, never a deployment image.
"""
from pathlib import Path
import hashlib
import json
import sys
import os
for var in ('MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[var]='1'
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'price'))
sys.path.insert(0,str(ROOT/'utility'))
from route import Circuit, np, softmax, log_softmax, norm
from price import gelu, Pairs
import law
import replay

def center(x):
    return x-x.mean(1,keepdims=True)

def ridge(x,target):
    # one solve for all seven alternatives per observation, with the intercept unpenalised
    z=x.reshape(-1,x.shape[-1])
    y=target.ravel()
    m=z.mean(0)
    w=np.linalg.solve((z-m).T@(z-m)+np.eye(z.shape[1]),(z-m).T@(y-y.mean()))
    return np.r_[w,y.mean()-m@w]

def compile_edits(c):
    a=c.a
    x=a.Z[c.fit]
    z=a.z0[c.fit]
    free=np.flatnonzero(np.all(a.Hcur[c.fit]==0,axis=(0,1)))
    # Must be outside the four editable adapter channels.
    ix=free[free>=4][:2]
    assert len(ix)==2
    yield 'base',None,None
    yield 'prior',None,None
    yield 'temp8',None,None
    # A single dormant detector of the over-predicted tail class.
    target=np.broadcast_to(np.array([3.]+[-3.]*6),z.shape)
    w=ridge(x,target)
    gate=gelu(x@w[:-1]+w[-1])
    contrast=lambda y:float((y[:,0]-y[:,1:].mean(1)).mean())
    gain=(contrast(np.log(c.hist)[None])-contrast(z))/contrast(gate)
    yield 'unit',ix[:1],np.r_[w,gain][None]
    yield 'unit_zero_output',ix[:1],np.r_[w,0.][None]
    yield 'unit_flip',ix[:1],np.r_[w,-gain][None]
    # Two opposite GELUs embed one linear correction exactly in real arithmetic.
    # Prior only, remove input variation only, or a residual of 1/8.
    for name,b in [('linear_prior',np.log(c.hist)[None]),
                   ('linear_flat',np.zeros_like(z)),('linear_eighth',np.log(c.hist)[None]+z/8)]:
        v=ridge(x,center(b-z))
        k=np.r_[v,1.]
        yield name,ix,np.stack([k,-k])
        if name=='linear_prior':
            yield 'linear_positive',ix[:1],k[None]
            yield 'linear_negative',ix[1:],-k[None]
            # Readout-only negative control. The incoming rows are untouched.
            yield 'out_alone',ix,np.array([[1.],[-1.]])
            # Column permutation destroys alignment and preserves all row norms.
            perm=np.random.default_rng(73014).permutation(768)
            k[:768]=k[perm]
            yield 'linear_scrambled',ix,np.stack([k,-k])

def render(c,name,ids,rows):
    a=c.a
    if rows is None:
        z=dict(base=a.z0,prior=np.broadcast_to(np.log(c.hist),a.z0.shape),temp8=a.z0/8)[name]
        return z,dict(coefficients=0)
    # Replacement branch representation. Exact original incoming rows beyond
    # the editable LoRA support are not available in the historical activation archive.
    patch=np.ascontiguousarray(rows,dtype='<f4')
    data=patch.tobytes()
    digest=lambda b:hashlib.sha256(b).hexdigest()
    image=bytearray(len(data))
    before=digest(image)
    old=a.Hcur[:,:,ids]@(a.w+a.l-a.p)[ids]
    try:
        image[:]=data
        verify=np.frombuffer(image,dtype='<f4').reshape(patch.shape).astype(float)
        assert np.array_equal(verify,patch) and np.isfinite(verify).all()
        if patch.shape[1]==1:
            y=a.Hcur[:,:,ids]
            mismatch=None
        else:
            s=a.Z@verify[:,:768].T+verify[:,768]
            y=gelu(s)
            mismatch=None
            if len(ids)==2:
                assert np.all(verify[0]==-verify[1])
                mismatch=float(np.max(abs(y[:,:,0]-y[:,:,1]-s[:,:,0])))
                assert mismatch<1e-11
        z=a.z0-old+y@verify[:,-1]
        # Independently evaluate the complete 768-column circuit.
        h=a.Hcur.copy()
        h[:,:,ids]=y
        u=a.w+a.l-a.p
        u[ids]=verify[:,-1]
        zz=h@u+a.bias
        np.testing.assert_allclose(z,zz,atol=2e-12,rtol=0)
        detail=dict(indices=ids.tolist(),coefficients=int(verify.size),sha=digest(image),
                      untouched_old_contribution=float(np.max(abs(old))),
                      combined_l2=norm(verify),identity_error=mismatch)
    finally:
        image[:]=bytes(len(data))
        assert digest(image)==before
    return z,detail

def quality(a,z,idx):
    keep=idx&(a.y>=0)
    y=a.y[keep]
    p=z[keep]
    t=p.argmax(1)
    old=a.z0[keep].argmax(1)
    return dict(n=len(y),nll=float(-log_softmax(p,1)[np.arange(len(y)),y].mean()),
           pair=float(Pairs(a.day[keep],y).loss(p)),hits=int(np.sum(t==y)),
           lost=int(np.sum((old==y)&(t!=y))),flips=int(np.sum(old!=t)),
           tail=int((t==0).sum()))

def control(db,z):
    v={**db,'Y_z':z}
    p=law.panel(v,'Y')
    ts=p.t//law.DAY
    dates=np.unique(ts)
    result=[]
    for d in dates:
        ids=np.where(ts==d)[0]
        action=law.decide(p,ids,None,'v8')
        result.append([replay.score(action,p.y[ids],l,f) for l,f in replay.SC])
    result=np.array(result)
    return {key:replay.aggregate(result[s]) for key,s in [('C',slice(3,6)),('F',slice(6,None))]}

def study(path):
    c=Circuit(path)
    a=c.a
    d=law.load(path/'R13/control/sample.npz')
    np.testing.assert_allclose(d['Y_z'],a.z0,rtol=0,atol=1e-6)
    assert np.array_equal(d['Y_t'][d['Y_ix']]//law.DAY,a.day)
    dead=np.all(a.Hcur[c.fit]==0,axis=(0,1))
    out=dict(dormant_fit=int(dead.sum()),still_zero=int((dead&np.all(a.Hcur==0,axis=(0,1))).sum()),arms={})
    for name,k,e in compile_edits(c):
        z,detail=render(c,name,k,e)
        if name in ('unit_zero_output','out_alone'):assert np.array_equal(z,a.z0)
        assert np.min(d['beta']+d['alpha']*softmax(z,1))>=0
        out['arms'][name]=dict(image=detail,dev=quality(a,z,c.dev),test=quality(a,z,c.tst),
                                  control=control(d,z))
    return out

if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    print(json.dumps(study(Path(sys.argv[1])),allow_nan=False,indent=1))
