"""Full-state signed taps for arbitrary real hidden rows, fixed designs."""
from design import *
from full_rank import dyadic,D,norm,refine,adj,F,ceil
from itertools import combinations

ASEED=480399191
KEEP=[j for j in range(86)if j not in (6,75)]
N=84


def panel(seed,count):
    worlds0=worlds.sample(seed,count,'hidden-rank')
    rng=np.random.default_rng(seed+777)
    controls=[]
    for p in worlds0:
        t=int(rng.integers(1,7))
        s=CTX.initial(p)
        for _ in range(t):
            legal=CTX.legal(p,s)
            if legal[2] and rng.random()<.74:a=2
            elif legal[3] and rng.random()<.4:a=3
            else:a=1
            due=CTX.due_request(p,s,a)
            c=None
            if due is not None:
                if p['failure_probability']>0 and rng.random()<.25:
                    c=dict(observation_tick=due,failure=True)
                else:c=dict(observation_tick=due,observation=int(rng.integers(2)))
            s=CTX.successor(p,s,a,c)
        controls.append((p,s))
    return controls


def columns(cfg,controls):
    p=inputs(cfg,[controls])[0]
    assert np.array_equal(p[:,5],2*p[:,6])
    ext=np.column_stack((p,np.ones(len(p))))
    return ext[:,KEEP],ext


def maximal(C):
    den=1;num=0;checked=0
    rows=[tuple(t)for t in C.T]
    products={(a,b):adj(rows[a],rows[b]) for a,b in combinations(range(len(rows)),2)}
    total={k:sum(map(abs,v))for k,v in products.items()}
    for i,j,k in combinations(range(len(rows)),3):
        a,b,c=rows[i]
        x,y,z=products[j,k]
        det=abs(a*x+b*y+c*z)
        if det==0:return None
        scale=max(total[j,k],total[i,k],total[i,j])
        if scale*den>num*det:num,den,where=scale,det,(i,j,k)
        checked+=1
    return F(num*D,den),where,checked


def certificate(H):
    N=H.shape[1]
    assert H.shape[0]==N+3
    h=dyadic(H)
    A=dyadic(np.linalg.pinv(H,rcond=1.e-17))
    C=dyadic(np.linalg.qr(H,mode='complete')[0][:,N:].T)
    for _ in range(3):
        C=refine(C,h,A)
        A=A+((np.eye(N,dtype=object)*D**2-A@h)@A+D*D//2)//(D*D)
    a=F(norm(A),D)
    c=F(norm(C),D)
    e=F(norm(A@h-np.eye(N,dtype=object)*D**2),D**2)
    g=F(norm(C@h),D**2)
    if max(e,g)>=1:return dict(full=False,reason='no exact left inverse bound')
    proof=maximal(C)
    if proof is None:return dict(full=False,reason='vanishing minor')
    alpha,where,n=proof
    margin=1-e-a*alpha*g
    if margin<=0:return dict(full=False,reason='defect not small enough')
    return dict(full=True,triples=n,largest=where,alpha=ceil(alpha),
           beta=ceil(a*(1+alpha*c)/margin),norm_a=float(a),err_a=float(e),
           err_c=float(g),margin=float(margin))


def actual(x):
    # Replace x75 by the exact residual of the binary mass words and rescale.
    # A nonsingular real change of basis on columns other than x6.
    residual=(dyadic(x[:,43:76]).sum(axis=1)-D)*(1<<40)
    col=np.asarray(residual,dtype=float)/float(D)
    assert np.array_equal(dyadic(col),residual)
    return np.column_stack((x[:,KEEP],col))


if __name__=='__main__':
    cfg=make_parent(0)[0]
    q=panel(ASEED,87)
    h,v=columns(cfg,q)
    print(np.linalg.svd(h,compute_uv=False)[-8:],np.linalg.svd(v,compute_uv=False)[-8:])
    print(certificate(h))
