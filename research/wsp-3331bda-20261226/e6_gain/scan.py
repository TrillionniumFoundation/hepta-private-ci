"""Generate proposals and sparse separating functionals. Check them independently."""
from columns import *
def sep(A,r,S,L,margin=0):
    active=list(np.flatnonzero(r+margin>0))
    for _ in range(200):
        x=A[np.ix_(active,S)]
        b=r[active]+margin
        lp=linprog(np.zeros(len(S)),A_ub=-x,b_ub=-b,bounds=(None,None),method='highs',
              options={'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9})
        opt=None
        if lp.success:
            qp=minimize(lambda t:.5*(t@t),lp.x,jac=lambda t:t,constraints={'type':'ineq',
                'fun':lambda t:x@t-b,'jac':lambda t:x},method='SLSQP',options={'ftol':1.e-12,'maxiter':300})
            u=qp.x
            opt=u@u
            if opt>L:
                lam=np.maximum(qp.multipliers,0)
                if not (lam@r[active]>np.sqrt(L)*np.linalg.norm(lam@x)):
                    opt=None
            if opt is not None and opt<=L:
                v=np.zeros(147)
                v[S]=u
                miss=r+margin-A@v
                if miss.max()<1e-9:return v,None
                assert miss[active].max()<1e-8
                miss[active]=-np.inf
                active.extend(np.argsort(-miss)[:min(5,int(sum(miss>1.e-9)))])
                continue
        if opt is None:
            x=A[np.ix_(active,S)]
            sol=linprog(-b,A_eq=np.vstack((x.T,np.ones(len(active)))),b_eq=np.r_[np.zeros(len(S)),1.],
                    bounds=(0,None),method='highs',options={'primal_feasibility_tolerance':1e-9})
            assert sol.success
            lam=np.maximum(sol.x,0)
        y=np.zeros(len(r))
        y[active]=lam/lam.sum()
        return None,y
    raise ValueError('no convergence')
def ray(A,r,d,mask,new,L):
    w=(A.T@d)**2
    z=(r@d)**2/L-w[mask].sum()
    assert z>0 and r@d>0
    return w[new]/z
def choose(cuts,k):
    # At fixed k, seek support maximizing minimum slack of all accumulated cuts.
    from scipy.optimize import milp,Bounds,LinearConstraint
    n=len(cuts[0])
    a=np.minimum(1.1,np.array(cuts))
    obj=np.r_[np.zeros(n),-1.]
    v=np.c_[a,-np.ones(len(a))]
    cons=[LinearConstraint(v,0,np.inf),LinearConstraint(np.r_[np.ones(n),0],k,k)]
    r=milp(obj,integrality=np.r_[np.ones(n),0],bounds=Bounds(0,np.r_[np.ones(n),1.1]),
        constraints=cons,options={'time_limit':5.,'mip_rel_gap':1.e-6})
    if not r.success and (r.x is None or r.x[-1]<1.):raise ValueError('suggestion timed out')
    return np.flatnonzero(r.x[:-1]>.5),r.x[-1]
def explore(f,root,maximum=250):
    b,A,r,t,loc,mask,new=costs(f)
    L=1-b@b
    cuts=[];certs=[]
    k=0;S=[]
    t0=time.process_time()
    for step in range(maximum):
        v,d=sep(A,r,np.r_[mask,new[S]],L)
        if v is not None:
            w,_=sep(A,r,np.r_[mask,new[S]],L,2**-22)
            print('feasible',k,step,np.linalg.norm(v),None if w is None else np.linalg.norm(w),flush=True)
            with (root/'sol.npz').open('xb') as q:np.savez(q,S=S,v=v,w=w if w is not None else v)
            break
        a=ray(A,r,d,mask,new,L)
        assert a[S].sum()<1.-1.e-7
        cuts.append(a);certs.append(d)
        with (root/'cuts.bin').open('ab') as q:q.write(d.astype('<f8').tobytes())
        while True:
            S,value=choose(cuts,k)
            if value>=1.-1.e-8:break
            print('numerical lower',k+1,'cuts',len(cuts),'upper',value,'cpu',time.process_time()-t0,flush=True)
            k+=1
        if step%10==0:print('proposal',step,k,time.process_time()-t0,flush=True)
if __name__=='__main__':
    root=Path(sys.argv[2])
    root.mkdir(mode=0o700)
    explore(Frozen(Path(sys.argv[1])),root)
