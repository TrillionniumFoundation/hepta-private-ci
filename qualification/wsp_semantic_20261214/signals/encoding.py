"""Fixed, label-free historical path encodings for conditional empirical models."""
import numpy as np
from state import state

def haar(n):
    assert n>0 and n&(n-1)==0
    rows=[np.ones(n)/np.sqrt(n)]
    width=n
    while width>=2:
        for start in range(0,n,width):
            z=np.zeros(n);z[start:start+width//2]=1/np.sqrt(width)
            z[start+width//2:start+width]=-1/np.sqrt(width);rows.append(z)
        width//=2
    H=np.stack(rows);assert np.allclose(H@H.T,np.eye(n),atol=1.e-14)
    return H

def encodings(raw,anchor,slots,train):
    g=state(raw,anchor,slots)
    values={k:v[1]for k,v in g.items()}
    base=np.column_stack([values['clock'],values['liquidity']])
    full=np.column_stack(list(values.values()))
    mid=(raw[:,:,1].astype(float)+raw[:,:,2])/2
    r=1.e4*np.log(mid/mid[:,-1,None]);t=raw[:,:,0].astype(float)
    time=(t-t[:,:1])/(t[:,-1:]-t[:,:1])
    spread=1.e4*(raw[:,:,2]-raw[:,:,1])/mid
    curve=np.array([np.interp(np.linspace(0,1,32),ti,ri)for ti,ri in zip(time,r,strict=True)])
    coeff=curve@haar(32).T
    # Signature through order two, with antisymmetric area separated explicitly.
    path=np.stack([time,r-r[:,:1],spread-spread[:,:1]],axis=2)
    delta=np.diff(path,axis=1)
    first=delta.sum(1)
    second=np.einsum('ntj,ntk->njk',path[:,:-1],delta)+.5*np.einsum('ntj,ntk->njk',delta,delta)
    areas=np.stack([second[:,i,j]-second[:,j,i]for i,j in [(0,1),(0,2),(1,2)]],1)
    rv=(np.diff(r,axis=1)**2).sum(1)
    signature=np.column_stack([first,areas,first**2,rv,np.ptp(r,axis=1),values['reset_even'][:,[1,4]]])
    rawrep=dict(calendar_liquidity=base,native24=np.column_stack([base,values['path_even'],values['path_odd'][:,:6]]),
                path65=full,haar44=np.column_stack([base,coeff]),signature25=np.column_stack([base,signature]))
    normal={};result={}
    for name,a in rawrep.items():
        m=a[train].mean(0);sd=a[train].std(0).clip(.01)
        result[name]=((a-m)/sd).clip(-4,4)
        normal[name]=dict(mean=m,scale=sd)
    rng=np.random.default_rng(20261214)
    x=result['path65'];omega=rng.normal(size=(x.shape[1],64))/np.sqrt(x.shape[1]);b=rng.uniform(0,2*np.pi,64)
    result['rff64']=np.sqrt(2)*np.cos(x@omega+b)
    normal['rff64']=dict(omega=omega,phase=b)
    assert all(np.isfinite(a).all()for a in result.values())
    return result,normal
