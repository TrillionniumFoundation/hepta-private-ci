"""Condition on the final terminal row. Train-only feasibility and minimal norm searches."""
from paths import *
from scipy.optimize import linprog,minimize
import time
def system(f,b,kept,margin=0):
    base=f.Y.copy()
    base[:,3]+=f.H@b
    I,C=np.where((np.arange(6)!=f.A[:,None])&f.L&kept[:,None])
    T=f.A[I]
    scores=f.scores(base)
    rhs=margin+scores[I,C]-scores[I,T]
    K=np.zeros((6,3))
    K[1:4]=np.eye(3)
    M=K[T]-K[C]
    ok=np.any(M!=0,1)
    if np.any(rhs[~ok]>0):raise ValueError(('terminal',float(rhs[~ok].max())))
    A=(M[ok,:,None]*f.H[I[ok],None]).reshape(-1,147)
    return A,rhs[ok],float(-rhs[~ok].max()),np.stack((I[ok],C[ok]),axis=1)
def minq(A,b,fixed=None):
    if fixed is None:fixed=np.zeros(A.shape[1])
    rhs=b-A@fixed
    # Finite active-set expansion. Numerical proposal only, no infeasibility claim.
    n=A.shape[1]
    active=sorted(np.where(rhs>0)[0].tolist())
    if not active:return fixed,0
    for step in range(200):
        x=A[active];u=rhs[active]
        res=linprog(np.zeros(n),A_ub=-x,b_ub=-u,bounds=(None,None),method='highs',
                    options={'primal_feasibility_tolerance':1e-9})
        if not res.success:return None,step
        qp=minimize(lambda t:.5*(t@t),res.x,jac=lambda t:t,
            constraints={'type':'ineq','fun':lambda t:x@t-u,'jac':lambda t:x},method='SLSQP',
            options={'ftol':1.e-12,'maxiter':300})
        y=qp.x
        gaps=rhs-A@y
        if gaps.max()<1e-9:return y+fixed,step
        if max(gaps[active])>=1e-9:return None,step
        active=sorted(set(active)|set(np.argsort(-gaps)[:min(5,int(sum(gaps>1e-9)))].tolist()))
    return None,step
def matrix(f,kind):
    d=np.asarray(f.D,float)[:3].ravel()
    live=np.where(d!=0)[0]
    bias=np.eye(147)[:,[48,97,146]]
    split=np.eye(3).repeat(49,axis=0)*d[:,None]
    sets=dict(q=d[:,None],qb=np.c_[d,bias],rows=split,rowsb=np.c_[split,bias],mask=np.eye(147)[:,live],all=np.eye(147))
    v=sets[kind]
    u,a,t=np.linalg.svd(v,full_matrices=False)
    return u[:,a>1.e-12]
def screen(f,keep):
    b=np.asarray(f.D[3],float)
    print('source active',np.count_nonzero(np.asarray(f.D,float),axis=1))
    A,r,t,loc=system(f,b,keep)
    print('system',A.shape,'bad',sum(r>0),'fixed slack',t)
    for k in ('q','qb','rows','rowsb','mask','all'):
        t0=time.process_time()
        M=matrix(f,k)
        x,steps=minq(A@M,r+2**-20)
        if x is None:print(k,M.shape[1],None,steps)
        else:
            w=M@x
            print(k,M.shape[1],np.linalg.norm(w),np.sqrt(w@w+b@b),np.min(A@w-r),steps,round(time.process_time()-t0,3))
if __name__=='__main__':
    f=Frozen(Path(sys.argv[1]))
    w=WorldBank(f)
    screen(f,np.ones(len(f.H),bool))
    screen(f,w.kept)
