"""Calibration with shared legal states. No hidden model access for selection."""
from judge import *
import scipy.linalg as la

DRAFT=184954331
MAXIMUM=112


def code(t):
    return [(),(0,),(0,1),(0,2)].index(alg.legal(*t))


def choose(A,total,must=0,groups=None,cap=None):
    # Forced leading rows are reused, with no model scores encountered.
    used=np.zeros(len(A),bool)
    chosen=[]
    n=A.shape[1]
    rank=0
    residual=A.copy()
    for tick in range(total):
        if rank<n:
            value=np.sum(residual**2,axis=1)
        else:
            Z=A[chosen]
            value=np.sum(np.linalg.solve(Z.T@Z,A.T).T*A,axis=1)
        value[used]=-np.inf
        if groups is not None:
            counts=np.bincount(groups[used],minlength=4)
            value[counts[groups]>=cap]=-np.inf
        idx=tick if tick<must else int(np.argmax(value))
        assert np.isfinite(value[idx])
        if rank<n:
            r=residual[idx].copy()
            if np.linalg.norm(r)>1.e-10:
                r/=np.linalg.norm(r)
                for _ in range(2):residual-=(residual@r)[:,None]*r[None,:]
                rank+=1
        chosen.append(idx)
        used[idx]=True
    assert rank==n
    return chosen


def first(cfg,seed=DRAFT,root=4):
    raw=[u for u in candidates(seed)if code(u)]
    include=[]
    for p in worlds.DOMAIN['prior_distance']:
        include.extend([i for i,(u,s)in enumerate(raw)if s['tick']==0 and u['prior_distance']==p][:root])
    pool=[raw[i]for i in include]+[e for i,e in enumerate(raw)if i not in include]
    Z=columns(cfg,pool)[0]
    U=np.linalg.svd(Z,full_matrices=False)[0]
    chosen=choose(U,MAXIMUM,must=len(include),groups=np.array([code(u)for u in pool]),cap=50)
    return [pool[i]for i in chosen]


def matrix(net,pairs):
    x=columns(net,pairs)[1]
    return design(net['network'],[x[:,:85]])[0]


def assemble(front,schedules,seed,adaptive=True):
    # Reuse every first-layer state as a legal continuation measurement.
    # B is an additional scalar at a subset of those same 156 states.
    groups=[]
    reserves=probes(seed+2,256)
    for k in (1,2,3):
        base=[t for t in schedules if code(t)==k]
        rows=base+reserves[k]
        idx=choose(matrix(front,rows),52,len(base))if adaptive else list(range(52))
        groups.append([rows[i]for i in idx])
    union=sum(groups,[])
    positions=choose(matrix(front,union),52)if adaptive else list(range(0,156,3))
    allplans=[[union[i]for i in positions],*groups]
    unique={canonical(c)for g in allplans for c in g}
    assert len(unique)==156 and all(canonical(t)in unique for t in schedules)
    return allplans


def initiate(cfg,index,schedules,bits):
    x=columns(cfg,schedules)[1]
    y,kept,bad=log_front(cfg,schedules,x,index,bits)
    theta,j=decode_front(x[kept][:,KEEP],y,bits)['ridge']
    if abs(theta).max()>2.:return None,'coefficient exceeds quotient box'
    if np.linalg.svd(x[kept][:,KEEP],compute_uv=False)[-1]<9.e-12:
        return None,'ill-conditioned hidden design'
    guard=Lifted(x[kept])
    if not guard.intervals(y,theta,j,bits):return None,'gross error unresolved'
    # Evaluator-only audit of the sensor and isolated coordinate.
    validate_front(cfg,x[kept],y,bits)
    assert np.array_equal(bad,j)
    return restore(cfg,theta),(guard,x[kept],y,theta,j,bits)


def develop():
    cfg=make_parent(0)[0]
    q=first(cfg)
    held=worlds.sample(SECOND,96,'new-real-front')
    for n in (88,92,96,104,112):
        print(n,Counter(map(code,q[:n])),flush=True)
        for bits in (24,28):
            front,info=initiate(cfg,0,q[:n],bits)
            if front is None:
                print('fail',info);continue
            controls=assemble(front,q[:n],DRAFT)
            obs=output(cfg,0,controls)
            model=head(front,obs)
            nodes=trace(held,model)
            sensor=Projection(*info)
            p=proof(sensor,obs,nodes)
            if p is None:
                print('failed output');continue
            audit(nodes,p,cfg)
            print(bits,p['sizes'],summary(nodes,p['points']),flush=True)


if __name__=='__main__':develop()
