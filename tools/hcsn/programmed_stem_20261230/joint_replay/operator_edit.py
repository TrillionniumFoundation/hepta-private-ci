"""Compare old keys and replay to an analytic edit on the 1B-recovered leased stem."""
import json,tempfile,sys
from pathlib import Path
from hashlib import sha256
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'joint_consumers'))
from archive import Archive
REF='a344ea8e4c45f4105bd9aa1bc7ac6109be872c24'
PARENT='e83a67a5ec847e38e0595704aff7414819d22361c7f9149effc23916045c0173'
NATIVE='b904368062925df70beee2f3d72a45f7308986298a0a6b179fc8948987ed25b1'
TARGET='positive-receipt-margin-v1;other-six-families-numeric-v1'
CLOCK='explicit-numeric32-box-half-clock-v1'
def digest(b):return sha256(b).hexdigest()
def start(source,image,compiler,dest):
    f=source/'tools/hcsn/replayed_feature_edit_20261230'
    dep=json.loads((f/'SOURCE_DEPENDENCIES.json').read_bytes())
    for p in dep['files']:
        assert digest((source/p['path']).read_bytes())==p['sha256']
    meta=json.loads((f/'QUALIFICATION.json').read_bytes())
    assert digest((f/'editor.py').read_bytes())==meta['source_sha256']['editor.py']
    sys.path.insert(0,str(source.resolve()))
    from tools.hcsn.leased_stem_20261230.model import Stem
    from tools.hcsn.leased_stem_20261230.hia_kernel import NativeAffineStep,compile_kernel
    artifact=Archive.load(image).parts['lease']
    old=Stem.loads(artifact)
    assert old.identity==PARENT and old.exact_receipt and old.backend=='hia-f64'
    assert compile_kernel(compiler,dest)['build']['artifact_sha256']==NATIVE
    return old,NativeAffineStep(dest)
def recode(m):
    # Change the basis of the residual stream and the unit of the physical clock.
    d=np.where(np.arange(m.config.width)%3==1,-1,1).astype('f4')
    theta={k:a.copy() for k,a in m.core.items()}
    for k,a in theta.items():
        if k.startswith('input_projection.') or '.out.' in k:
            a*=d.reshape((-1,)+(1,)*(a.ndim-1))
        elif k.endswith('weight'):
            assert k.split('.')[2] in ('drive','time','gate')
            a*=d[None,:]
        else:assert k.endswith('bias')
    stem=type(m)(m.config,theta,m.readout,2*m.rates,m.memory_weights,encoder=CLOCK,
                 backend=m.backend,parent=m.identity,contract=TARGET,exact_receipt=True)
    return stem,d
def calibrated(old,new,d):
    w=old.readout.copy()
    w[:,:len(d)]*=d
    # Add +1/2 exclusively for the done logit at receipt +1.
    w[21,-3:]+=np.array([.25,-.25,.25],'f4')
    return new.replace_readout(w)
def history(seed,lengths,mode):
    rng=np.random.default_rng(seed)
    out=[]
    for i,n in enumerate(lengths):
        x=rng.uniform(-1,1,(n,32))
        t=np.exp(rng.uniform(-12,10,n))
        if mode=='protected':
            x[:,0]=0
            if i%2:x[0,0]=-1
        elif mode=='edit':
            x[:,0]=0
            x[0,0]=1
        else:
            x[:,0]=rng.choice([-1,0,1],n,p=[.15,.7,.15])
            if i%4==0:x[:,1:]=0
            if i%4==1:x[:,1:]=np.sign(x[:,1:])
            if i%4==2:x[:,1:]*=.001
            t[::7]=0.
            t[3::11]=1e6
        out.append((x,t))
    return out
def replay(m,native,episodes,conversion):
    ys=[];xs=[];rs=[];states=sha256()
    for x,t in episodes:
        s=m.initial()
        r=0
        for obs,delta in zip(x,t,strict=True):
            if obs[0]:r=int(obs[0])
            raw=float(delta)
            assert conversion in (1,.5) and raw*conversion/conversion==raw
            y,s,f=m.step(obs,s,elapsed=raw*conversion,native=native)
            assert s.receipt==r
            for a in [s.boundary,s.ready,s.memory]:
                states.update(a.tobytes())
            ys.append(y);xs.append(f);rs.append(r)
    return np.array(xs),np.array(ys),np.array(rs),states.hexdigest()
def target(y,r):
    t=y.copy()
    t[r==1,21]+=.5
    return t
def measure(y,t):
    e=np.abs(y-t)
    return dict(rows=len(t),max=float(e.max()),other=float(np.delete(e,21,axis=1).max()),
        done=float(e[:,21].max()),outOfTolerance=int(np.sum(e.max(axis=1)>2e-6)),
        argmaxChanges=int(np.sum(y.reshape(-1,7,4).argmax(2)!=t.reshape(-1,7,4).argmax(2))),
        receiptMisclassifications=int(np.sum(y[:,20:24].argmax(1)!=t[:,20:24].argmax(1))))
def infer(x,w):return np.stack([w.astype('f8')@z for z in x])
def run(old,native):
    from tools.hcsn.replayed_feature_edit_20261230.editor import solve_replayed_readout
    new,d=recode(old)
    exact=calibrated(old,new,d)
    blob=exact.dumps()
    exact=type(old).loads(blob)
    assert old.core_id!=new.core_id==exact.core_id and new.identity==exact.parent
    data=history(620012,[2]*6,'protected')+history(620013,[2]*2,'edit')
    x,y,r,a=replay(old,native,data,1)
    u,v,rr,b=replay(new,native,data,.5)
    assert a==b and np.array_equal(x[:,:64]*d,u[:,:64]) and np.array_equal(x[:,64:],u[:,64:])
    assert np.array_equal(r,rr)
    t=target(y,r)
    assert np.sum(r==1)==4
    arms={'noRepair':new.readout,'closedForm':exact.readout}
    status={}
    for name,features in [('oldKeys',x),('replayed',u)]:
        w,m=solve_replayed_readout(new.readout,features,t,protected_rows=12)
        status[name]={k:m[k] for k in ['rank','retained_condition_number','feasibility_max_abs_residual']}
        arms[name]=w
    # Coverage ablation independent of evaluation. Use extra *new* rows to identify the whole map.
    spanning=history(620015,[3,5,7,9]*5,'coverage')
    fullx,fully,fr,cs=replay(old,native,spanning,1)
    fullu,_,gr,ds=replay(new,native,spanning,.5)
    assert cs==ds and np.array_equal(fr,gr)
    y0=target(fully,fr)
    order=np.argsort(fr==1,kind="stable")
    w,m=solve_replayed_readout(new.readout,fullu[order],y0[order],protected_rows=int(np.sum(fr!=1)))
    assert m['rank']==fullu.shape[1]
    status['spanning']={k:m[k] for k in ['rank','rows','protected_rows','retained_condition_number','feasibility_max_abs_residual']}
    status['spanning']['coefficientError']=float(np.max(abs(w-exact.readout)))
    status['spanning']['storageError']=measure(infer(fullu,w),y0)
    arms['spanning']=w
    stats={k:{'fit':measure(infer(u,w),t),'writeNorm':float(np.linalg.norm(w-new.readout))} for k,w in arms.items()}
    unseen=history(620014,[1,3,7,17,33,65]*4,'unseen')
    xx,yy,rr,a=replay(old,native,unseen,1)
    uu,vv,q,b=replay(exact,native,unseen,.5)
    assert a==b and np.array_equal(rr,q)
    tt=target(yy,rr)
    assert np.array_equal(vv,tt)
    for k,w in arms.items():
        stats[k]['unseen']=measure(infer(uu,w),tt)
    _,wrong,_,_=replay(exact,native,unseen,1)
    stats['wrongClock']={'unseen':measure(wrong,tt)}
    try:new.step(np.zeros(32),old.initial(),native=native)
    except ValueError:pass
    else:raise AssertionError('state copied across cores')
    return dict(source=REF,artifact=digest(blob),parent=old.identity,newCore=new.core_id,child=exact.identity,
        updatedCoreF32=sum(int(np.sum(old.core[k]!=v)) for k,v in new.core.items()),
        updatedRates=int(np.sum(new.rates!=old.rates)),updatedReadoutF32=int(np.sum(exact.readout!=old.readout)),
        changedTargets=int(np.sum(rr==1)),heldHistories=len(unseen),solve=status,arms=stats,
        latentDigest=a,oldStateRejected=True,native=native.calls,activated=False)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    with tempfile.TemporaryDirectory() as tmp:
        m,n=start(*[Path(a) for a in sys.argv[1:4]],Path(tmp))
        print(json.dumps(run(m,n),indent=1,sort_keys=True))
