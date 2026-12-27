"""Conditioning via public-only legal short histories."""
from rank_input import *
import scipy.linalg as sla


def candidates(seed):
    controls=panel(seed,640)
    dom=worlds.DOMAIN
    schedules=iter(worlds.sample(seed+1,2000,'early'))
    def add(prior,dts,drives,act,y):
        p=next(schedules)
        p['prior_distance']=prior
        for i,(dt,dr) in enumerate(zip(dts,drives,strict=True)):
            p['duration'][i]=dt
            p['drive'][i]=dr
            p['read_delay'][i]=1
            p['reliability'][i]=.9
        CTX.validate_public(p)
        controls.append((p,state(p,act,y)))
    for prior in dom['prior_distance']:
        for _ in range(10):add(prior,[],[],[],0)
        for dt,dr in product(dom['duration'],dom['drive']):
            for act,y in (([1],0),([2],0),([2],1)):
                add(prior,[dt],[dr],act,y)
        for t,u,dr,sr in product(dom['duration'][:2],dom['duration'][:2],dom['drive'],dom['drive']):
            for a,y in product(([2,1],[2,2],[1,2]),(0,1)):
                add(prior,[t,u],[dr,sr],a,y)
    return controls


def select(X,n):
    U=np.linalg.svd(X,full_matrices=False)[0]
    indices=sla.qr(U.T,pivoting=True,mode='economic')[2][:N].tolist()
    while len(indices)<n:
        Z=U[indices]
        gain=np.sum(np.linalg.solve(Z.T@Z,U.T).T*U,axis=1)
        gain[indices]=-np.inf
        indices.append(int(np.argmax(gain)))
    return indices


def all_designs(cfg):
    pool=candidates(ASEED+1)
    a=columns(cfg,pool)[0]
    print('panel',a.shape,np.linalg.svd(a,compute_uv=False)[-6:],flush=True)
    chosen=select(a,128)
    out={'random':panel(ASEED,87)}
    for n in (87,128):out['early'+str(n)]=[pool[j]for j in chosen[:n]]
    return out


def diagnose(h,x,q):
    s=np.linalg.svd(h,compute_uv=False)
    return dict(sha=sha256(canonical(q)).hexdigest(),count=len(h),
                absolute_max=float(abs(h).max()),
                mass_error=float(abs(x[:,43:76].sum(1)-1).max()),
                times=dict(Counter(s['tick']for p,s in q)),
                sigma_min=float(s[-1]),sigma_max=float(s[0]),
                condition=float(s[0]/s[-1]),
                certificate=certificate(h)if len(h)==87 else None)


if __name__=='__main__':
    cfg=make_parent(0)[0]
    for key,q in all_designs(cfg).items():
        h,x=columns(cfg,q)
        print(key,diagnose(h,x,q))
