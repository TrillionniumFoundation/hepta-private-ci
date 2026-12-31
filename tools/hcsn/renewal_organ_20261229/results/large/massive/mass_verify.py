"""Independently check the cone projection, compare with the full active set, and stress high fanout."""
import numpy as np,time
from mass_parallel import parallel,rows,require
from clock_draw import save
from joint_margin_dual import solve_joint_margin_edit,JointMarginDomainError
def check(d):
    rng=np.random.default_rng(346926709)
    suite=[]
    for turn in range(96):
        n=int(rng.integers(1,13));q=int(rng.integers(2,13));cut=int(rng.integers(0,6))
        width=n+cut+4
        W=rng.normal(size=(q,width))
        H=np.column_stack((rng.normal(size=(n,cut)),np.eye(n)+rng.normal(size=(n,n))*(.09/n),rng.normal(size=(n,4))*(.08/n)))
        m=rng.uniform(.2,4.,n);y=rng.integers(q,size=n)
        A,log=parallel(W,H,y,m,cut)
        ref=solve_joint_margin_edit(W,H,y,margins=m,protected_basis=np.eye(width,cut))
        diff=np.linalg.norm(A-ref.requested_delta)
        require(diff<1e-8 and np.all(A[:,:cut]==0),'direction')
        suite.append([n,q,log['rho'],log['updates'],float(diff),log['max_infeasibility'],abs(log['energy_gap'])])
    refusal=[]
    W=np.zeros((3,3));H=np.eye(3);y=np.arange(3)
    for key,z in [('identical',np.ones_like(H)),('rank',H*0),('nonfinite',np.full_like(H,np.nan)),
                  ('coupled',H+.4)]:
        try:parallel(W,z,y,1.,0)
        except ValueError as e:refusal.append([key,str(e)])
        else:raise AssertionError('unsafe acceptance')
    broad=[]
    for n,q in ((24,60),(96,256),(256,1024)):
        H=np.eye(n);W=np.zeros((q,n));y=np.arange(n)%q
        a=time.process_time()
        delta,log=parallel(W,H,y,1.,0)
        elapsed=time.process_time()-a
        exact=np.full((q,n),-1./q);exact[y,np.arange(n)]+=1
        require(abs(delta-exact).max()<=1e-12 and log['active_constraints']==n*(q-1),'fanout')
        broad.append(dict(n=n,q=q,elapsed=elapsed,log=log))
    save(d,'mass_verify.json',dict(controls=refusal,fanout=broad,suite=suite))
