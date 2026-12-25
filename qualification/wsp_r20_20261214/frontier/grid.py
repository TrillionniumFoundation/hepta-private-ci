"""Retrospective gain lattice. Select on C before inspecting F within each arm."""
from common import *
from scipy.special import log_softmax
import json

def grid(c,d,h,q):
    # Shared cached F64 inputs, coefficients on exactly representable dyadic grid.
    bank,uniqs={},[]
    idx=[]
    lost=[]
    prev=[]
    val=[]
    z0=c.a.z0
    a=c.a
    wins=z0.argmax(1)
    keep=(wins==a.y)&(a.y>=0)
    val_ids=c.dev&(a.y>=0)
    # classify against all 348, score only last 6 days of actions.
    where=d['Y_ix']>=120
    off=d['Y_ix'][where]-120
    coef=np.array([[criterion(d,i,b) for b in (1,2)] for i in np.flatnonzero(where)],float)
    for j in range(0,len(q),256):
        batch=q[j:j+256]
        z=z0[None]+batch[:,0,None,None]*h[None,:,:,0]+batch[:,1,None,None]*h[None,:,:,1]
        changed=(z.argmax(2)!=wins[None])
        lost.append(np.stack([changed[:,keep].sum(1),changed[:,keep&~c.tst].sum(1),changed[:,keep&(a.day<=a.days[5])].sum(1)],-1))
        prev.append(changed.sum(1))
        val.append(-log_softmax(z[:,val_ids],2)[:,np.arange(val_ids.sum()),a.y[val_ids]].mean(1))
        e=np.exp(z[:,where])
        r=np.einsum('sbrj,lsj->lsbr',coef,e)

        wc,wp,cp=np.moveaxis(r,-1,0)
        act=np.where((wc<=0)&(wp<=0),0,np.where(cp>=0,1,-1))
        tab=np.zeros((len(batch),240,3),np.int8)
        tab[:,off,1:]=act
        tab=tab.reshape(len(batch),60,4,3)
        rights=np.full((len(batch),60),2,dtype=np.int8)
        steps=[]
        for s in range(4):
            chosen=np.take_along_axis(tab[:,:,s],rights[:,:,None],axis=2)[:,:,0]
            steps.append(chosen)
            rights-=np.abs(chosen)
        paths=np.stack(steps,-1)
        for row in paths:
            key=row.tobytes()
            if key not in bank:
                bank[key]=len(uniqs)
                uniqs.append(row.copy())
            idx.append(bank[key])
    paths=np.array(uniqs)
    ids=np.asarray(idx)
    C=calc(paths[:,:30],d['Y_pay'][120:240])[ids]
    F=calc(paths[:,30:],d['Y_pay'][240:])[ids]
    return C,F,np.concatenate(lost),np.concatenate(prev),np.concatenate(val),ids,paths

def assess(c,d,h,q):
    C,F,lost,flips,val,ids,paths=grid(c,d,h,q)
    both=(C[:,0]==12)&(F[:,0]==12)
    delete=(C[:,1]==12)&(F[:,1]==12)
    e=(q*q).sum(1)
    old=min(range(len(q)),key=lambda j:(val[j],e[j],j))
    # C is the sole historical control panel used for these two selectors.
    fit=min(range(len(q)),key=lambda j:(-C[j,0],-C[j,1],-C[j,7],-C[j,8],e[j],j))
    keep=min(np.flatnonzero(lost[:,2]==0),key=lambda j:(-C[j,0],-C[j,1],-C[j,7],-C[j,8],e[j],j))
    def result(j):
        z=c.a.z0+h@q[j]
        observed=score_actions(d,z[None])[0,30:]
        assert np.array_equal(observed,paths[ids[j]])
        a=control(d,z)
        for key,t in [('C',C),('F',F)]:
            np.testing.assert_allclose(np.array(a[key]['nominal'])[[0,3]],t[j,3:5],atol=1.e-10,rtol=0)
        return dict(xy=q[j].tolist(),C=C[j].tolist(),F=F[j].tolist(),old_lost=int(lost[j,0]),
                    dev_NLL=val[j],test=quality(c.a,z,c.tst))
    # Full lattice counts are retrospective. The two windows are never pooled for selection.
    return dict(points=len(q),paths=len(paths),C_pass=int((C[:,0]==12).sum()),F_pass=int((F[:,0]==12).sum()),
                C_delete=int((C[:,1]==12).sum()),F_delete=int((F[:,1]==12).sum()),both_delete=int(delete.sum()),
                both=int(both.sum()),both_paths=len(np.unique(ids[both])),
                survivors=int((both&(lost[:,0]==0)).sum()),flip_min=int(flips[both].min()) if both.any() else None,
                by_dev=result(old),by_C=result(fit),by_protected_C=result(keep))

def experiment(path):
    c,d,ref=load(path)
    xy=np.arange(-64,65)/8
    q=np.stack(np.meshgrid(xy,xy),axis=-1).reshape(-1,2)
    out={}
    for name,k,w in compile_edits(c):
        if name in ('linear_prior','linear_flat','linear_eighth','linear_scrambled'):
            a=np.array(w,dtype='<f4').astype(float)
            h=np.stack([gelu(c.a.Z@r[:-2]+r[-2]) for r in a],-1)
            if name=='linear_prior':assert np.array_equal(h,ref)
            r=assess(c,d,h,q)
            print(name,r['both'],r['both_delete'],r['by_C']['xy'],r['by_C']['F'][0],file=sys.stderr,flush=True)
            out[name]=r
    # Same 16,641 distinct gain proposals. Start with 16,385 dyadics and add 128
    # half-step offsets on each side of zero, each separated by a full 64 steps.
    extra=(np.arange(128)*64+32.5)/1024
    t=np.sort(np.r_[np.arange(-8192,8193)/1024,extra,-extra])
    assert len(np.unique(t))==len(q)
    for name,sign in [('linear',-1),('even',1)]:
        r=assess(c,d,ref,np.stack([t,t*sign],axis=1))
        print(name,r['both'],r['both_delete'],r['by_C']['xy'],r['by_C']['F'][0],file=sys.stderr,flush=True)
        out[name]=r
    return out

if __name__=='__main__':
    if not __debug__:raise SystemExit('need assertions')
    print(json.dumps(experiment(Path(sys.argv[1])),indent=1,allow_nan=False))
