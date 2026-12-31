"""Developer search for a hard old-hit loss constraint. No old held-out examples."""
from r2_vec import initial,draw,trace,families
import numpy as np
def sample(n,seed):
    rng=np.random.default_rng(seed)
    bank,decays=initial()
    out=[]
    for law in families:
        x,y=draw(rng,n,law)
        h,e=trace(x,bank,decays)
        out.append(h*y[:,None])
    return np.array(out)
def report(a,b):
    prior=a[:,:,0]>0
    win=(b>0)
    lost=np.mean((prior[:,:,None]&~win),1)
    gain=np.mean(win,1)-prior.mean(1)[:,None]
    margin=np.minimum((.02-lost).min(0),gain[[0,3]].min(0)-.05)
    return margin,gain,lost
def simple():
    a=sample(49152,227399136)
    co=[(r,f,s)for r in (-2,-1.5,-1,-.75,-.5,-.25,0,.5,1,2)
        for f in np.arange(3,9)/16 for s in (-6,-4,-3,-2,-1,0,1,2,3,4,6)]
    z=[]
    for offset in range(0,len(co),40):
        basis=co[offset:offset+40]
        M=np.stack([[1+r,r,f*(1+s),f*s]for r,f,s in basis],axis=1)
        m,g,l=report(a,a@M)
        z.extend([(m[i],tuple(map(float,c)),g[:,i],l[:,i])for i,c in enumerate(basis)])
    for m,c,g,l in sorted(z,reverse=True)[:6]:
        print(float(m),c,np.round(g,4),np.round(l,4),flush=True)
    f,r,s,t=a.transpose(2,0,1)
    # Strong first-order separation, avoid intervention on large fast margins.
    x=np.stack([f, -r, s, -t, f+r,s+t],axis=2)
    y=f-.375*(s+2*t)-(f+r)
    for i in range(6):
        relevant=(np.sign(y[i])!=np.sign(f[i]))
        hit=(f[i]>0)if i in (0,3)else(f[i]<0)
        q=x[i,relevant&~hit]
        if i in (0,3):q=-q
        print(i,len(q),np.round(q.mean(0),5),np.round(q.std(0),5))
