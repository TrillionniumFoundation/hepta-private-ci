"""Independent NumPy evaluator. All arrays of classes may be permuted within a head."""
from fractions import Fraction
import math
import numpy as np
from action_metrics import weights,require
from test_hits import exact,hits

FEE=np.array([4,8,8,16])
FIXED=[(0,0)]+[(i+1,j) for i in range(4) for j in range(5) if j!=i+1]


def ordering(events):
    start,src,dest=0,[],[]
    for clip in events:
        time=[Fraction(r['begin']) for r in clip]
        require(sorted(time)==time,"order")
        for a,x in enumerate(time):
            b=next((b for b,y in enumerate(time) if y>=x+1),None)
            if b is not None:
                src.append(start+a)
                dest.append(start+b)
        start+=len(clip)
    return np.array(src),np.array(dest)


def schedule(panel,src,dest):
    valid=panel.valid[src].copy()
    row=np.arange(len(src))[:,None]
    col=np.arange(1,4)
    valid[row,col,panel.targets[src,1:]]=False
    labels=panel.targets[dest]
    require((panel.group[src]==panel.group[dest]).all() and
             valid[row,np.arange(4),labels].all() and
             (valid.sum(-1)==panel.counts-np.array([0,1,1,1])).all(),'eligibility')
    return valid,labels,weights(panel.group[src])


def quality(t,cost):
    price=np.broadcast_to(cost,t.shape[:-1])
    joint=t.prod(-1)
    g=t.sum(-1)/8+joint/2
    return np.concatenate([t,np.stack((joint,g,price,hits(t)*np.exp(price/256)),-1)],-1)


def score(x,w):
    y=w@x
    require(abs(w.sum()-1)<1e-12 and min(y[:4])>=0 and max(y[:4])<=1+1e-12 and
            33-1e-12<=y[6]<=64+1e-12,'score bounds')
    return dict(heads=y[:4].tolist(),joint=float(y[4]),gross=float(y[5]),price=float(y[6]),
                mean=float(y[5]-y[6]/256),ce=-math.log(y[7]))


def combine(x,z,root,first,policy):
    # x has [N,8] entries. z has [N,4,K,5,8], including a masked repeated head.
    d=(z*policy[...,None]).sum(3)
    y=(first[...,None]*d).sum(2)
    return x*root[:,:1]+(y*root[:,1:,None]).sum(1)


def greedy(p):
    return np.eye(5)[p.argmax(-1)]


def fixed_actions(x,z,first):
    return np.stack([x if not i else (first[:,i-1,:,None]*z[:,i-1,:,j]).sum(1)
                     for i,j in FIXED],1)


def plan(base,root,first,follow,late,labels,w,preset=None):
    n,_,k=first.shape
    require(labels.shape==base.shape==(n,4) and follow.shape==(n,4,k,5)
        and late.shape==(n,4,k,4) and root.shape==(n,5),'shapes')
    legal=~np.eye(5,dtype=bool)[1:]
    require(not (follow*~legal[:,None,:]).any(),'repeat')
    for v in (root,first,follow):
        require(v.min()>=0 and np.max(abs(v.sum(-1)-1))<1e-12,'mass')
    require(min(base.min(),late.min())>=0 and max(base.max(),late.max())<=1,'target')
    fees=40+FEE[:,None,None]+np.r_[1,FEE]
    require(fees.shape==(4,1,5) and fees.max()==72 and
            int(fees[:,0,:][legal].max())==64,"prices")
    keep=~np.eye(4,dtype=bool)[:,None,None]
    change=np.eye(5,dtype=bool)[:,1:]
    other=np.where(change,late[:,:,:,None],base[:,None,None,None])
    hit=(np.arange(k)==labels[...,None])
    t=np.where(keep,other,hit[...,None,None])
    prob=(first*hit).sum(-1)
    moved=np.where(keep,other,prob[...,None,None,None])
    x,z,z0=quality(base,33),quality(t,fees),quality(moved,fees)
    zp,zm=(quality(np.where(keep,other,v),fees) for v in (1.,0.))
    # The second controller sees the correct first draw, a shadow, or only its marginal.
    observed=combine(x,z,root,first,follow)
    shadow=combine(x,z0,root,first,follow)
    avg=(follow*first[...,None]).sum(2,keepdims=True)
    marginal=combine(x,z,root,first,avg)
    tol=max(float(abs(observed[:,:4]-shadow[:,:4]).max()),
            float(abs(observed[:,6]-shadow[:,6]).max()),float(abs(observed[:,6]-marginal[:,6]).max()))
    require(tol<1e-12,'marginal preservation')
    slope=((zp-zm)[...,7]*follow).sum(-1)
    cov=(first*(hit-prob[...,None])*slope).sum(-1)
    v=(first*(slope-(first*slope).sum(-1,keepdims=True))**2).sum(-1)
    bound=np.sqrt(prob*(1-prob)*v)
    oriented=(root[:,1:]*cov).sum(-1)
    err=float(abs(observed[:,7]-shadow[:,7]-oriented).max())
    require(err<1e-12 and (abs(cov)<=bound+1e-13).all(),"covariance")
    fixed=fixed_actions(x,z,first)
    costs=np.einsum('n,ns->s',w,fixed[...,7])
    best=int(costs.argmin()) if preset is None else FIXED.index(tuple(preset))
    b=np.where(legal[:,None,:],z[...,7],np.inf).argmin(-1)
    yp=np.take_along_axis(z,b[...,None,None],3).squeeze(3)
    q=np.concatenate([x[:,None],(first[...,None]*yp).sum(2)],1)
    oracle=q[np.arange(n),q[...,7].argmin(-1)]
    require((oracle[:,7,None]<=fixed[...,7]+1e-13).all() and
        (oracle[:,7]<=observed[:,7]+1e-13).all(),'upper bound')
    d=combine(x,z,greedy(root),first,greedy(follow))
    results={name:score(a,w) for name,a in [('immediate',x),('policy',observed),('shadow',shadow),
                ('marginal',marginal),('preset',fixed[:,best]),('greedy',d),('upper',oracle)]}
    return dict(scores=results,preset=FIXED[best],first=(w@root).tolist(),
                feedback_covariance=float(w@oriented),feedback_bound=float(w@(root[:,1:]*bound).sum(-1)),
                error=err,match=tol)


def test():
    rng=np.random.default_rng(652)
    n,k=9,11
    p=rng.random((n,4))
    f=rng.dirichlet(np.ones(k),(n,4))
    u=rng.dirichlet(np.ones(5),n)
    y=rng.integers(k,size=(n,4))
    s=rng.random((n,4,k,4))
    v=rng.dirichlet(np.ones(5),(n,4,k))*~np.eye(5,dtype=bool)[1:,None,:]
    v/=v.sum(-1,keepdims=True)
    w=rng.dirichlet(np.ones(n))
    require(len(FIXED)==17 and len(set(FIXED))==17,'plans')
    a=plan(p,u,f,v,s,y,w)
    for rank in ('policy','shadow','marginal'):
        total=0.
        for b in range(n):
            z=u[b,0]*math.exp(33/256)*exact(p[b])
            for i in range(4):
                for l in range(k):
                    for j in range(5):
                        if j==i+1:
                            continue
                        r=p[b].copy()
                        r[i]=float(l==y[b,i])
                        if j:
                            r[j-1]=s[b,i,l,j-1]
                        if rank=='shadow':
                            r[i]=f[b,i,y[b,i]]
                        v2=v[b,i,l,j] if rank!='marginal' else f[b,i]@v[b,i,:,j]
                        cost=40+FEE[i]+(FEE[j-1] if j else 1)
                        z+=u[b,i+1]*f[b,i,l]*v2*math.exp(cost/256)*exact(r)
            total+=w[b]*z
        require(abs(a['scores'][rank]['ce']+math.log(total))<1e-13,rank)
    b=plan(p,u,f,np.broadcast_to(v[:,:,:1],v.shape),np.broadcast_to(s[:,:,:1],s.shape),y,w)
    require(abs(b['feedback_covariance'])<1e-13,'feedback off')
    print('17 schedules, oracle, exact integration, fixed margins, feedback covariance passed')


if __name__=='__main__':
    test()
