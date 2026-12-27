"""Targeted range proof under joint first-layer measurement constraints."""
from actions_safe import *
from scipy.optimize import linprog,OptimizeWarning
import warnings
from full_rank import upper


class Slice:
    def __init__(self,info):
        _,x,y,theta,j,bits=info
        self.h=x[:,KEEP]
        self.y=y
        self.j=j
        self.R=(np.asarray(rounding(x),dtype=float)/float(D)+1.5*2.**-bits+LOCAL)*(1+1.e-12)
        self.g=dyadic(self.h)
        self.r=dyadic(self.R)
        self.o=dyadic(y)
        self.plan={}
        self.trials=self.success=0

    def matrices(self,bad):
        if bad not in self.plan:
            active=np.arange(len(self.R))!=bad
            H=self.h[active]
            U,s,_=np.linalg.svd(H,full_matrices=True)
            N=U[:,np.count_nonzero(s>self.R[active].max()):].T
            N=N/self.R[active].max()
            matrix=np.column_stack((N*self.R[active],N@H))
            self.plan[bad]=active,N,matrix
        return self.plan[bad]

    def one(self,c,j):
        # e=(y-H theta)/R. A valid upper bound is |c|_1.
        bad=self.j[j]
        active,N,A=self.matrices(bad)
        assert c[bad]==0
        scale=float(np.max(abs(c)))
        coarse=float(np.sum(abs(c)))*(1+1.e-10)+1.e-20
        if scale<1.e-18:return coarse
        objective=np.r_[-c[active]/scale,np.zeros(84)]
        target=N@self.y[active,j]
        self.trials+=1
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',OptimizeWarning)
            proposal=linprog(objective,A_eq=A,b_eq=target,
                    bounds=[(-1.,1.)]*sum(active)+[(-2.,2.)]*84,
                    method='highs-ds',options={'threads':1})
        if not proposal.success:return coarse
        # The floating LP may miss constraints. Check the proposed original-
        # basis direction as an exact dyadic inequality, with no LP tolerance.
        nu=(-proposal.eqlin.marginals@N)*scale
        a=dyadic(nu)
        residual=dyadic(c[active])*D-a*self.r[active]
        signed=a@self.o[active,j]+sum(abs(residual))+2*sum(abs(a@self.g[active]))
        self.success+=1
        return min(coarse,upper(F(signed,D**2)))

    def support(self,c):
        hi=np.array([self.one(row,j)for j,row in enumerate(c)])
        lo=-np.array([self.one(-row,j)for j,row in enumerate(c)])
        assert np.all(lo<=hi+1.e-12)
        return np.maximum(abs(lo),abs(hi))


def bound(poly,f,lam,x=None):
    g=f.data
    # True activation h = h0 - S e + tail. The sign of the linear
    # term is immaterial after absolute support over the two directions.
    c=np.einsum('i,ijk->jk',lam,g.S)
    resid=lam@g.H
    remainder=abs(lam)@g.E
    signal=abs(lam)@g.radius()
    if x is not None:
        c-=x.S[0]
        resid-=x.H[0]
        remainder+=x.E[0]
        signal+=x.radius()[0]
    radius=poly.support(c)
    cap=f.cap
    error=(abs(resid)@cap+(radius+remainder)@cap[:48]+abs(lam)@f.r)
    error+=1.e-12*(signal@cap[:48])
    error+=1.e-12*(1.+abs(lam)@(1.+abs(f.y)))*(1.+sum(cap))
    return float(lam@f.y),float(error*(1.+1.e-9)+2.e-11)


def prune(poly,bases):
    kept=[]
    audit=[]
    for group in bases:
        checked=[]
        for f in group:
            if len(group)==1:checked.append(f);continue
            y,r=bound(poly,f,f.null)
            audit.append([abs(y),r])
            if abs(y)<=r:checked.append(f)
        assert checked
        kept.append(checked)
    return kept,audit


def question(poly,g,bases,active):
    rows=[]
    for j,pool in enumerate(bases):
        if j not in active:
            rows.append((-np.inf,np.inf))
            continue
        bounds=[]
        for f in pool:
            lam=line(f,g.H@f.left)[0]
            y,r=bound(poly,f,lam,g)
            bounds.append([y-r,y+r])
        rows.append((min(a[0]for a in bounds),max(a[1]for a in bounds)))
    (bl,bh),(wl,wh),(rl,rh),(pl,ph)=rows
    lo,hi=np.tanh(bl/2),np.tanh(bh/2)
    return np.array([0.,wl,rl-wh,pl-wh,-hi,lo])-1.e-10,np.array([0.,wh,rh-wl,ph-wl,-lo,hi])+1.e-10


def appeal(info,sensor,t,p,obs,limit=6):
    poly=Slice(info)
    bases=plausible(output_frames(sensor,obs),obs)
    active,data=prune(poly,bases)
    lo=p['lo'].copy()
    hi=p['hi'].copy()
    if any(len(a)!=len(b)for a,b in zip(active,bases,strict=True)):
        for j in range(0,len(t.x),48):
            s=slice(j,j+48)
            u,v=conjunction(active,sensor.image(t.x[s]))
            lo[s]=np.maximum(lo[s],u)
            hi[s]=np.minimum(hi[s],v)
    before=separation(t,lo,hi)
    cases=[]
    required=[set(),{1},{1,2},{1,3},{0},{0}]
    for i in np.flatnonzero(before[0]<=1.e-10)[:limit]:
        a=t.act[i]
        rivals=np.flatnonzero(t.legal[i]&(hi[i]>=lo[i,a]-1.e-10))
        needed=set().union(*(required[k]for k in rivals))
        left,right=question(poly,sensor.image(t.x[i:i+1]),active,needed)
        lo[i]=np.maximum(lo[i],left)
        hi[i]=np.minimum(hi[i],right)
        cases.append([int(i),int(a),int(before[1][i]),float(before[0][i])])
    stats=separation(t,lo,hi)
    for r in cases:r.append(float(stats[0][r[0]]))
    assert np.all(lo<=hi)
    meta=dict(before=summary(t,p['points']),pruned=summary(t,before),after=summary(t,stats),
              decisions=cases,exclude=data,LP=poly.trials,checked=poly.success)
    return dict(points=stats,lo=lo,hi=hi,sizes=[len(u)for u in active]),meta


def main():
    held=worlds.sample(SECOND,96,'new-real-front')
    cfg=make_parent(0)[0]
    q=all_designs(cfg)['early128']
    x=columns(cfg,q)[1]
    prev=read(AREA/'fixed.json')
    results={}
    for index,k in enumerate(NAMES):
        if prev[k]['shared']['unknown']==0:continue
        ref=make_parent(index)[0]
        front,info=old_front(ref,index,q,x)
        obs=output(ref,index,probes(SEEDS[0],52))
        recovered=head(front,obs)
        t=trace(held,recovered)
        sensor=Projection(*info)
        trial=proof(sensor,obs,t)
        issue,meta=appeal(info,sensor,t,trial,obs)
        audit(t,issue,ref)
        print(k,meta,flush=True)
        results[k]=meta
    write('appeal.json',results)


if __name__=='__main__':main()
