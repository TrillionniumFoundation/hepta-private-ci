"""Incremental CPU-only linear and gated readout edits. No deployment operations."""
import numpy as np

from contexts import N,RADIUS,TOL,GAMMA,check,digest


def f64(x):
    return np.asarray(x,dtype=np.float64)


def peak(x):
    return float(np.max(abs(x),initial=0.))


def replay(h,w):
    return np.stack([f64(h)@f64(w).T,h@w.T,np.stack([w@v for v in h])])


def errors(result,goal):
    return peak(result-goal[None])


def initial(keys,head,shift):
    target=keys['edits']
    old=keys['keep']
    request=replay(target,head)[0]+shift
    anchor=replay(old,head)[0]
    check(errors(replay(old,head),anchor)<TOL,'initial FP32 profile')
    return request,anchor


def orthogonal(v,q):
    for _ in range(2):
        v=v-q.T@(q@v)
    return v


def rank_space(rows):
    scaled=f64(rows)
    norms=np.linalg.norm(scaled,axis=1)[:,None]
    _,s,vt=np.linalg.svd(scaled/np.maximum(norms,1e-200),full_matrices=False)
    return vt[s>32*np.finfo(float).eps*max(rows.shape)*max(1.,s[0])]


def direction(u,ctx,residual_norm,gamma):
    """Minimize ||d||^2+gamma||X d||^2 subject to u.d=1 for one novel row."""
    base=u/(u@u)
    if not gamma:
        return base,0.,residual_norm*float(np.linalg.norm(base))
    gram=ctx@ctx.T
    ev,basis=np.linalg.eigh(gram)
    ev=ev.clip(min=0.)
    reduced=basis.T@(ctx@u)
    def solve(scale):
        # Woodbury resolvent in the projected background row space.
        a=basis@(reduced*(scale/(1+ev*scale)))
        v=u-ctx.T@a
        return v/(u@v)
    def size(d):
        return residual_norm*float(np.linalg.norm(d))
    d=solve(gamma)
    proposed=size(d)
    if proposed<=RADIUS-1e-5:
        return d,gamma,proposed
    lo,hi=0.,gamma
    # If the minimum already lies in the guard band, try the unpenalized update.
    for _ in range(45):
        mid=(lo+hi)/2
        if size(solve(mid))>RADIUS-1e-5:
            hi=mid
        else:
            lo=mid
    return solve(lo),lo,proposed


class Linear:
    def __init__(self,h,w,y,penalized):
        self.h,self.w,self.w0=h,w.copy(),w.copy()
        self.want,self.anchor=initial(h,w,y)
        self.accept=[]
        self.penalty=GAMMA if penalized else 0.
        self.q=rank_space(h['keep'])
        self.ctx=f64(h['background'])/np.sqrt(len(h['background']))
        self.ctx-=(self.ctx@self.q.T)@self.q
        self.old_error=0.
        self.protected_error=0.

    def attempt(self,i):
        row=f64(self.h['edits'][i])
        u=orthogonal(row,self.q)
        residual=self.want[i]-f64(self.w)@row
        remaining=np.linalg.norm(u)
        required=np.linalg.norm(residual)
        stat=dict(admitted=False,projected=float(remaining),residual_norm=float(required),
                  directions=self.w.shape[1]-len(self.q))
        if remaining<=1e-10*np.linalg.norm(row):
            return dict(**stat,reason='span')
        need=float(required/remaining)
        stat['minimum']=need
        if need>RADIUS:
            return dict(**stat,reason='norm')
        v,g,raw=direction(u,self.ctx,required,self.penalty)
        increment=residual[:,None]*v
        check(peak(self.q@v)<1e-8 and abs(row@v-1)<1e-8,'projected solve')
        patch=(f64(self.w)+increment).astype('f')
        change=f64(patch)-self.w
        size=float(np.linalg.norm(change))
        stat.update(gamma=g,unconstrained=raw,step_norm=size)
        idx=self.accept+[i]
        valid=replay(self.h['edits'][idx],patch)
        old=errors(valid[:,:-1],self.want[self.accept])
        new=errors(valid[:,-1:],self.want[i:i+1])
        anchor=errors(replay(self.h['keep'],patch),self.anchor)
        if size>RADIUS or not np.isfinite(patch).all() or max(old,new,anchor)>TOL:
            return dict(**stat,reason='stored')
        # Commit only after replaying all three numeric profiles on every protected key.
        self.w=patch
        self.accept.append(i)
        self.old_error=max(self.old_error,old)
        self.protected_error=max(self.protected_error,anchor)
        q=u/remaining
        self.q=np.vstack((self.q,q))
        self.ctx-=(self.ctx@q)[:,None]*q
        stat.update(admitted=True,anchor=anchor,old=old,new=new,
                    cumulative=float(np.linalg.norm(f64(self.w)-self.w0)))
        return stat

    def predict(self,group):
        return self.h[group]@self.w.T

    def identity(self):
        return digest(self.w),len(self.accept)

    def snapshot(self):
        return dict(weights=self.w,ids=np.array(self.accept,np.int32))

    def diagnostics(self):
        return dict(rank=len(self.q),remaining=self.w.shape[1]-len(self.q),
             orthogonality=peak(self.q@self.q.T-np.eye(len(self.q))),
             fixed_head_distance=float(np.linalg.norm(f64(self.w)-self.w0)),
             serving_bytes=self.w.nbytes)


def distances(queries,centres):
    # Recompute near-cancellation cases directly. Duplicates must be at distance zero.
    a,b=f64(queries),f64(centres)
    magnitude=np.sum(a*a,axis=1)[:,None]+np.sum(b*b,axis=1)
    d2=magnitude-2*(a@b.T)
    uncertain=d2<=64*np.finfo(float).eps*a.shape[1]*magnitude
    for i,j in zip(*np.nonzero(uncertain)):
        t=a[i]-b[j]
        d2[i,j]=t@t
    check(np.isfinite(d2).all() and (d2>=0.).all(),'invalid squared distance')
    return d2


class Local:
    """Disjoint compact supports, or hard bytewise lookup. Dynamic state beyond the base head."""
    def __init__(self,h,w,y,features,lookup=False):
        self.h,self.w,self.features=h,w,features
        self.y,self.lookup=y,lookup
        self.want,self.anchor=initial(h,w,y)
        self.accept=[]
        self.left=np.empty((0,8),np.float32)
        self.right=features['edits']
        self.support=np.empty(0)
        self.old_error=self.protected_error=0.
        self.baseline={k:a@w.T for k,a in h.items()}
        self.base=replay(h['edits'],w)
        self.old=replay(h['keep'],w)
        if lookup:
            self.same={k:self.equal(a,self.right) for k,a in features.items()}
        else:
            self.d2={k:distances(a,self.right) for k,a in features.items()}
            self.dot={k:a@self.right.T for k,a in features.items()}
            self.norms=np.linalg.norm(f64(self.right),axis=1)
            self.norm2=np.stack([self.norms**2,np.diag(self.dot['edits']),
                                 np.array([v@v for v in self.right])])
        self.shrinks=0

    @staticmethod
    def equal(a,b):
        r=[x.tobytes() for x in b]
        return np.array([[x.tobytes()==key for key in r] for x in a])

    def attempt(self,i):
        trial=self.accept+[i]
        if self.lookup:
            if self.same['keep'][:,i].any() or self.same['edits'][self.accept,i].any():
                return dict(admitted=False,reason='identical_features')
            coefficient=self.y[i].astype('f')
            radius=self.support
            norm=float(np.linalg.norm(coefficient))
        else:
            d=np.sqrt(self.d2['edits'][self.accept,i])
            closest=np.sqrt(self.d2['keep'][:,i]).min()
            gap=min(closest,d.min(initial=np.inf))
            if gap<1e-9:
                return dict(admitted=False,reason='identical_features')
            radius=np.append(np.minimum(self.support,.49*d),min(self.norms[i]/16,.49*gap))
            coefficient=(self.y[i]/self.norms[i]**2).astype('f')
            norm=float(np.linalg.norm(f64(coefficient))*self.norms[i])
        left=np.vstack((self.left,coefficient))
        if norm>RADIUS or not np.isfinite(left).all():
            return dict(admitted=False,reason='norm')
        if self.lookup:
            result=self.base[:,trial]+left[None]
            result[1:]=result[1:].astype('f')
        else:
            # Support check holds for old centers as well. At its own center the gate is one.
            pair=self.d2['edits'][np.ix_(trial,trial)].copy()
            np.fill_diagonal(pair,np.inf)
            check((pair>(radius[:,None]+radius[None,:])**2).all(),'overlapping support')
            check((self.d2['keep'][:,trial]>radius**2).all(),'anchor in support')
            mult=self.norm2[:,trial,None]*left[None]
            result=self.base[:,trial]+mult
            result[1:]=(self.base[1:,trial].astype('f')+mult[1:].astype('f'))
        old=errors(result[:,:-1],self.want[self.accept])
        new=errors(result[:,-1:],self.want[i:i+1])
        anchor=errors(self.old,self.anchor)
        if max(old,new,anchor)>TOL:
            return dict(admitted=False,reason='stored')
        if not self.lookup:
            self.shrinks+=int(sum(radius[:-1]<self.support))
        self.support,self.left=radius,left
        self.accept.append(i)
        self.old_error=max(self.old_error,old)
        self.protected_error=max(self.protected_error,anchor)
        return dict(admitted=True,anchor=anchor,old=old,new=new,step_norm=norm)

    def predict(self,group):
        base=self.baseline[group]
        if not self.accept:
            return base
        if self.lookup:
            hit=self.same[group][:,self.accept].astype('f')
        else:
            gate=np.maximum(1-self.d2[group][:,self.accept]/self.support**2,0.)**2
            check(((gate>0).sum(axis=1)<=1).all(),'multiple active gates')
            hit=gate.astype('f')*self.dot[group][:,self.accept]
        return base+hit@self.left

    def identity(self):
        return digest(self.left) if self.accept else None,self.support.tobytes(),len(self.accept)

    def snapshot(self):
        return dict(left=self.left,radii=self.support,ids=np.array(self.accept,np.int32))

    def diagnostics(self):
        counts=len(self.accept)
        result=dict(serving_bytes=self.left.nbytes+self.right[self.accept].nbytes+self.support.nbytes)
        if not self.lookup and counts:
            centres=self.right[self.accept]
            norm=self.norms[self.accept]
            slope=np.abs(f64(self.left)).max(1)
            bound=slope*norm*(norm+self.support)
            result.update(old_radii_shrunk=self.shrinks,smallest_radius=float(self.support.min()),
                largest_radius=float(self.support.max()),largest_real_shift_bound=float(bound.max()),
                stacked_norm=float(np.linalg.norm(f64(self.left)*norm[:,None])),
                centres_sha256=digest(centres),feature_width=self.right.shape[1])
        return result
