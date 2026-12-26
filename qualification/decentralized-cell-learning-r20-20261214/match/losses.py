"""Same readout positions. Closed form and conjugate gradients on one loss; L-BFGS on a distinct margin loss."""
from prepare import *
from scipy.optimize import minimize
from scipy.linalg import solve_triangular

REG=(1.e-8,1.e-4)
WEIGHTS=(1,256)
MARGINS=(1.,16.,256.,4096.)
SETS=dict(jump=[3],all=list(range(7)))
METHODS=['direct','cg','margin']

def projection(z,y,rows):
    ix=np.arange(len(z))
    selected=z[ix,y]
    if rows==[3]:
        rival=z.copy()
        rival[:,3]=-np.inf
        # For non-jump targets, comparisons with two fixed classes are constants in every loss.
        r=np.where(y==3,np.maximum(0.,1+rival.max(1)-z[:,3]),
                       np.minimum(0.,selected-1-z[:,3]))
        return r[:,None]
    assert rows==SETS['all']
    q=z.copy()
    q[ix,y]=-np.inf
    others=np.sort(q,axis=1)[:,::-1]
    a=selected.copy()
    for k in range(6):
        a+=np.maximum(0.,others[:,k]+1-a)/(k+2)
    r=np.minimum(0.,a[:,None]-1-z)
    r[ix,y]=a-selected
    return r

def jacobi_cg(A,B,tol=1.e-10,cap=1024):
    """Simultaneous independent PCG for each output RHS. The iterates start at zero correction."""
    u=np.zeros_like(B)
    r=B.copy()
    inv=1./np.diag(A)[:,None]
    v=inv*r
    h=v.copy()
    dot=(r*v).sum(0)
    scale=np.maximum(1.e-16,np.linalg.norm(B,axis=0))
    active=np.linalg.norm(r,axis=0)>tol*scale
    count=0
    while active.any() and count<cap:
        z=A@h
        den=(z*h).sum(0)
        assert np.all(den[active]>0.)
        step=np.divide(dot,den,out=np.zeros_like(dot),where=active)
        u+=step*h
        r-=step*z
        v=inv*r
        new=(r*v).sum(0)
        count+=1
        active&=np.linalg.norm(r,axis=0)>tol*scale
        beta=np.divide(new,dot,out=np.zeros_like(dot),where=active)
        h=v+beta*h
        h[:,~active]=0.
        dot=new
    return u,count

def fitting(A,B,kind):
    if kind=='direct':u,steps=np.linalg.solve(A,B),1
    elif kind=='cg':u,steps=jacobi_cg(A,B)
    else:raise ValueError(kind)
    gradient=A@u-B
    gap=float((u*B).sum()) # linear term, checked with the quadratic below
    reduction=gap-.5*float((u*(gradient+B)).sum())
    return u,dict(iterations=steps,reduction=reduction,
            relative_gradient=float(np.linalg.norm(gradient)/max(np.linalg.norm(B),1.e-16)),
            absolute_gradient=float(np.linalg.norm(gradient)))

def statistics(X,z,y,rows):
    r=projection(z,y,rows)
    mask=(r!=0.).any(1)
    n=int(mask.sum())
    assert n>0
    G=X.T@X
    B=X.T@r
    active=X[mask]
    weighted=active.T@active
    return G,weighted,B,n

def system(G,T,B,penalty,weight,n):
    A=G+(weight-1)*T
    A.flat[::len(A)+1]+=penalty*n
    return A,weight*B

def correction_hinge(base,y,rows):
    allowed=np.zeros(7,dtype=bool)
    allowed[rows]=True
    # For y vs c no correction can affect a comparison with two fixed classes.
    keep=(allowed[None,:]|allowed[y,None])&(np.arange(7)[None,:]!=y[:,None])
    return np.where(keep,1+base-base[np.arange(len(y)),y,None],-np.inf)

def group_terms(pair,y,rows,X,D):
    ix=pair//7
    rival=pair%7
    coeff=(y[ix,None]==rows).astype('f8')-(rival[:,None]==rows)
    rows_data=[]
    for r in coeff.T:
        ids=np.flatnonzero(r)
        Z=(X[ix[ids]]@D.T)*r[ids,None]
        rows_data.append((ids,Z))
    return rows_data

def objective(u,penalty,violations,groups):
    delta=u.reshape(len(groups),-1)
    e=violations.copy()
    for v,(ids,Z) in zip(delta,groups):
        e[ids]-=Z@v
    np.maximum(e,0,out=e)
    g=penalty*delta
    for k,(ids,Z) in enumerate(groups):
        g[k]-=e[ids]@Z
    return .5*float(e@e+penalty*(u@u)),g.ravel()

def precondition(X,z,y,rows):
    G=X.T@X/len(X)
    G.flat[::len(G)+1]+=1.e-5
    P=np.linalg.cholesky(G)
    D=solve_triangular(P,np.eye(len(P)),lower=True)
    base=correction_hinge(z,y,rows)
    return D,base

def margin_fit(X,z,y,W,rows,D,base,penalty):
    active=base>0
    point=np.zeros(len(rows)*129)
    path=[]
    steps=0
    for outer in range(18):
        pair=np.flatnonzero(active)
        if not len(pair):return W.copy(),dict(iterations=0,path=[],relative_gradient=0.,status='no-op')
        groups=group_terms(pair,y,rows,X,D)
        violations=base.ravel()[pair]
        values=(penalty,violations,groups)
        initial=objective(np.zeros_like(point),*values)
        result=minimize(objective,point,args=values,method='L-BFGS-B',jac=True,
                     options=dict(maxiter=200,gtol=1.e-8,ftol=1.e-12,maxcor=20))
        point=result.x
        steps+=int(result.nit)
        delta=point.reshape(len(rows),129)@D
        updated=W.copy()
        updated[rows]+=delta
        score=z.copy()
        score[:,rows]+=X@delta.T
        residual=correction_hinge(score,y,rows)
        unseen=(residual>1.e-10)&(~active)
        grad=float(np.linalg.norm(result.jac)/max(np.linalg.norm(initial[1]),1.e-16))
        path.append(dict(steps=int(result.nit),active=len(pair),added=int(unseen.sum()),
              loss=float(result.fun),relative_gradient=grad,solver_code=int(result.status)))
        if not unseen.any():
            actual=.5*(np.square(np.maximum(0.,residual)).sum()+penalty*(point@point))
            assert np.isclose(actual,result.fun,rtol=1.e-7,atol=1.e-8)
            return updated,dict(iterations=steps,path=path,relative_gradient=grad,
                                status='stationary' if grad<1.e-4 else 'approximate')
        active|=unseen
    return updated,dict(iterations=steps,path=path,relative_gradient=grad,status='coverage-limit')
