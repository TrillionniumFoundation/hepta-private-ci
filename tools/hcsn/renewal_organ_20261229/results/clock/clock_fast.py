"""Independent vector form of the two pinned cells. No training labels or hidden process input."""
import numpy as np
from hcsn.clock_organ_20261230.model import load_cells,BAYES_P,BAYES_H,ClockOrgan
from hcsn.leased_stem_20261230.model import affine_coefficients
def table():
    out=[]
    for k,cell in load_cells().items():
        q=cell.core
        row={}
        for val in [-1.,0.,1.]:
            u=np.array([val,1.,0.,0.]);u=u/np.sqrt((val*val+1.)/4+cell.config.rms_eps)
            z=affine_coefficients(q['blocks.0.drive.weight']@u,q['blocks.0.time.bias'].astype(float),.02,1.)
            row[int(val)]=np.stack([z[n]for n in ('db','g','rb','da','ra')])
        out.append(np.stack([row[i]for i in (-1,0,1)]))
    return np.stack(out,axis=1) # symbol x cell x coefficient x lane
def sig(m):return .01+.98/(1.+np.exp(-4*m))
def norm(ll):
    z=np.exp(ll-ll.max(1,keepdims=True))
    return z/z.sum(1,keepdims=True)
def vectors(x,*,bayes=True,history=False):
    if x.ndim!=2 or not np.isin(x,[-1,1]).all()or x.shape[1]<1:raise ValueError('binary rows')
    bank=table();n,t=x.shape
    v=np.zeros((n,2));e=v.copy()
    alpha=bank[1,:,0,0]
    b=np.full((n,2,4),.5);a=b.copy();mem=b.copy()
    hl=np.zeros((n,3));el=hl.copy()
    decay=np.exp(-1.);gain=-np.expm1(-1.)
    if bayes:
        bp=np.repeat(BAYES_P,len(BAYES_H));bh=np.tile(BAYES_H,len(BAYES_P))
        post=np.full((n,len(bp)),.5);bl=np.zeros_like(post)
    trace=[]
    for j in range(t+1):
        y=x[:,j] if j<t else np.zeros(n,'i1')
        if j<t:
            for ll,m in ((hl,v),(el,e)):
                p=sig(m)
                ll[:,:2]+=np.where(y[:,None]>0,np.log(p),np.log1p(-p))
                ll[:,2]-=np.log(2.)
                ll-=np.logaddexp.reduce(ll,axis=1)[:,None]
            if bayes:
                prior=bh+(1.-2.*bh)*post if j else post
                z=np.where(y[:,None]>0,bp,1.-bp)
                w=prior*z;mass=w+(1.-prior)*(1.-z)
                bl+=np.log(mass)
                post=w/mass
        q=bank[y.astype('i4')+1]
        b=q[:,:,0]*b+q[:,:,1]*a+q[:,:,2]
        a=q[:,:,3]*a+q[:,:,4]
        mem=decay*mem+gain*b
        z=(6*(b[:,:,:2]-.375)/2.)*float(np.float32(1/3))
        v=2.*(z[:,:,0]-z[:,:,1])
        e=alpha*e+(1-alpha)*y[:,None]
        if history:trace.append(v.copy())
    wh=norm(hl);we=norm(el)
    ret=dict(margins=v,ewma=e,wh=wh,we=we,hl=hl,el=el,b=b,a=a,memory=mem,
       hcsn_mix=(wh[:,:2]*v).sum(1),ewma_mix=(we[:,:2]*e).sum(1),last=x[:,-1],majority=x.sum(1))
    if bayes:ret['unknown_bayes']=(norm(bl)*(2.*post-1.)).sum(1)
    if history:ret['trace']=np.stack(trace,axis=1)
    return ret
