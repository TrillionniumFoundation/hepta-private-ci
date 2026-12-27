"""Weight-only constructors. Outside scoring, examples and model forwards."""
from itertools import combinations
import math
import numpy as np

def decoder(E,D):
    """Proposals in real arithmetic; output one decoder increment per arm."""
    d,k=E.shape
    if D.shape!=(k,d) or not np.isfinite(E).all() or not np.isfinite(D).all() or E.min()<0:
        raise ValueError('expected nonnegative feature frame and matching decoder')
    gram=E@E.T
    L=np.linalg.cholesky(gram)
    goal=np.linalg.solve(gram,E).T
    step=goal-D
    # Whiten by the actual probe metric before enforcing a rank budget.
    u,s,v=np.linalg.svd(step@L,full_matrices=False)
    rank1=np.linalg.solve(L.T,(s[0]*np.outer(u[:,0],v[0])).T).T
    # Exact solution with d changed entries overall. Each row can be
    # minimized separately conditional on its support, then combine rows.
    rhs=E.T-D@gram
    choices=[np.zeros_like(D)];length=[0]
    for n in range(1,d+1):
        for mask in combinations(range(d),n):
            t=np.zeros_like(D)
            t[:,mask]=np.linalg.solve(gram[np.ix_(mask,mask)],rhs[:,mask].T).T
            choices.append(t);length.append(n)
    gains=np.sum(np.stack(choices)*rhs,axis=2)
    dp={0:(0.,())}
    for row in range(k):
        nxt={}
        for old,(v0,p) in dp.items():
            for j,n in enumerate(length):
                m=old+n
                if m>d:continue
                val=v0+gains[j,row]
                if m not in nxt or val>nxt[m][0]:nxt[m]=(val,p+(j,))
        dp=nxt
    best,indices=max(dp.values(),key=lambda x:x[0])
    sparse=np.stack([choices[j][i] for i,j in enumerate(indices)])
    return dict(untouched=np.zeros_like(D),tied=E.T-D,full=step,rank1=rank1,sparse=sparse),dict(
        rank_remaining=float(s[1:]@s[1:]),sparse_gain=float(best))

def delay(P,R,H):
    if int(H)!=H or H<1 or P.shape!=(len(R),len(R)) or R.shape[1]!=2:
        raise ValueError('delayed binary chain')
    if not np.isfinite(P).all() or not np.isfinite(R).all() or np.min(P)<0 or np.max(abs(P.sum(1)-1))>1.e-12:
        raise ValueError('transition')
    A=R.copy()
    for _ in range(1,H):A=P@A
    return np.argmax(A,axis=1)

def write_sparse(E,D,actions,skip=True,margin=1.):
    """One state column per uncertain decision, plus at most one global sign correction."""
    n,d=E.shape
    if (d<n or (d-n)%2 or D.shape!=(2,n) or n<2 or len(actions)!=n or
        not np.isin(actions,[0,1]).all() or not np.isfinite(E).all() or not np.isfinite(D).all() or margin<=0):
        raise ValueError('shape or nonfinite')
    D1=D.copy();E1=E.copy()
    u=D1[1]-D1[0]
    # Guarantee a well-conditioned positive and a negative anchor unit.
    # A normal draw could have very small nonzero signs, so choose the
    # strongest sign first and fix the weakest opposing coordinate if needed.
    k=int(np.argmax(abs(u)))
    orient=1 if u[k]>=0 else -1
    alt=int(np.argmin(np.where(np.arange(n)==k,np.inf,orient*u)))
    if -orient*u[alt]<1.e-3:
        D1[1,alt]=D1[0,alt]-orient
    u=D1[1]-D1[0]
    if max(u)<1.e-3 or min(u)>-1.e-3:raise ValueError('no well-conditioned pair')
    pending=E[:,n:].reshape(n,-1,2)
    lo=pending.min(2).sum(1); hi=pending.max(2).sum(1)
    floor=[]
    for x,action in enumerate(actions):
        p=u*(2*int(action)-1)
        # Lower bound positive terms separately, upper bound adverse terms.
        terms=p*np.maximum(0.,E[:,x]+np.where(p>=0,lo,hi))
        if not skip or terms.sum()<margin:
            candidates=[]
            for j in np.flatnonzero(p>=1.e-3):
                others=terms.sum()-terms[j]
                target=(margin-others)/p[j]-lo[j]
                if others>=margin:target=-lo[j]
                candidates.append((abs(target-E[j,x]),j,target))
            _,j,target=min(candidates)
            E1[j,x]=target
            terms[j]=p[j]*max(0.,target+lo[j])
        floor.append(float(terms.sum()))
    if min(floor)<margin-1.e-9:raise ArithmeticError('margin')
    return E1-E,D1-D,float(min(floor))

def proposals(E,D,P,R,H):
    n=len(R)
    if E.shape!=(n,n+2*(H-1)):raise ValueError('incompatible queue')
    I=np.pad(np.eye(n),((0,0),(0,2*(H-1))))
    def dense(t):
        return I-E,np.eye(2)[t].T-D
    y=delay(P,R,H)
    x,u,lower=write_sparse(E,D,y)
    z,v,_=write_sparse(E,D,y,skip=False)
    return dict(original=(E*0,D*0),zero=(-E,-D),dense=dense(y),immediate=dense(delay(P,R,1)),
        off_by_one=dense(delay(P,R,H+1)),decoder_only=(E*0,np.eye(2)[y].T-D),
        static=(z,v),sparse=(x,u)),lower
