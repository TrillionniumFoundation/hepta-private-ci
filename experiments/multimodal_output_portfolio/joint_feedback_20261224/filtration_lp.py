"""Optimize a simultaneous lower bound. Reprice decisions and dual slacks independently."""
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix
from filtration_math import lower,require

SCALE=1.e4
Q=1<<24


def settle(w):
    a=np.maximum(w,0.)
    a=a/a.sum(-1,keepdims=True)
    x=np.floor(Q*a).astype(np.int64)
    for i in range(2):
        rows=(x.sum(-1)<Q).nonzero()
        ix=(Q*a-x).argmax(-1)[rows]
        x[(*rows,ix)]+=1
    require((x.sum(-1)==Q).all() and (abs(x-Q*a)<1.00001).all(),"quantization")
    return x


def value(geo,rows,policy):
    return np.mean([lower(geo,r,w)for r,w in zip(rows,policy,strict=True)],0)


def solve(geo,rows,ref):
    # Auxiliary variables are lower values in root units, scaled for the LP.
    P=len(rows)
    C,I,A=rows[0][0].shape
    m=P*C*A
    order=np.arange(m).reshape(P,C,A)
    group=m
    row=0
    cols=[]
    rr=[]
    vals=[]
    caps=[np.ones(m)]
    def add(i,j,a):
        ii,jj,v=np.broadcast_arrays(i,j,np.asarray(a))
        cols.append(jj.ravel())
        rr.append(ii.ravel())
        vals.append(v.ravel())
    root=[]
    span=[]
    for p,(data,ranges,_)in enumerate(rows):
        for t in (2,1,0):
            cell=geo.G[t]
            index=np.arange(group,group+cell.n*I).reshape(cell.n,I)
            group+=index.size
            if t==2:
                edge=order[p,:,None,:]
                weight=data*SCALE
                limit=abs(weight).max(2)
            else:
                to=cell.h[geo.G[t+1].ix]
                edge=last
                limit=geo.up[t]@limit
            for ratio in ranges[t]:
                dest=np.arange(row,row+index.size).reshape(index.shape)
                row+=index.size
                add(dest,index,1.)
                if t==2:
                    add(dest[:,:,None],edge,-ratio[:,None,None]*weight)
                else:
                    add(dest[to],edge,-ratio[to,None])
            limit=limit*ranges[t][1][:,None]
            caps.append(limit.ravel())
            last=index
        root.append(last)
        span.append(limit.sum(0))
    final=np.arange(row,row+I)
    row+=I
    add(final,group,1.)
    for a in root:
        add(final,a,-1./P)
    caps.append([float(np.mean(span,0).max())+1.])
    bound=np.concatenate(caps)
    require(len(bound)==group+1 and (bound>=0.).all(),"box")
    mat=coo_matrix((np.concatenate(vals),(np.concatenate(rr),np.concatenate(cols))),shape=(row,group+1)).tocsr()
    mat.eliminate_zeros()
    j=np.arange(m)
    eq=coo_matrix((np.ones(m),(j//A,j)),shape=(m//A,group+1)).tocsr()
    rhs=np.zeros(len(bound))
    rhs[-1]=1.
    limits=np.column_stack((-bound,bound))
    limits[:m,0]=0.
    res=linprog(-rhs,A_ub=mat,b_ub=np.zeros(row),A_eq=eq,b_eq=np.ones(m//A),bounds=limits,
                method="highs",options={"dual_feasibility_tolerance":1.e-9,"primal_feasibility_tolerance":1.e-9})
    require(res.success,"LP")
    # For Ax <= 0 any nonnegative multiplier gives c.x <= (c-A'lambda).x.
    # Take the supremum on each simplex and the verified symmetric value boxes.
    dual=np.maximum(-res.ineqlin.marginals,0.)
    cost=rhs-mat.T@dual
    maximum=(cost[:m].reshape(-1,A).max(1).sum()+abs(cost[m:])@bound[m:])/SCALE
    w=np.maximum(0.,res.x[:m].reshape(P,C,A))
    w/=w.sum(2,keepdims=True)
    raw=value(geo,rows,w)
    ticks=settle(w)
    q=value(geo,rows,ticks/Q)
    nominal=np.eye(A)[ticks.argmax(2)]
    deterministic=value(geo,rows,nominal)
    weak=float(q.min())
    used=weak>1.e-10
    selected=ticks if used else (ref*Q).astype(np.int64)
    verified=value(geo,rows,selected/Q)
    optimum=-res.fun/SCALE
    require(maximum+1.e-10>=max(0.,float(raw.min()),float(verified.min())) and
            abs(raw.min()-optimum)<1.e-8 and verified.min()>=-1.e-12,"checked bounds")
    details=dict(rows=row,variables=len(bound),nnz=mat.nnz,steps=res.nit,lp=optimum,primal=float(raw.min()),
                 upper=float(maximum),q24=weak,robust=float(verified.min()),apply=used,
                 deterministic=float(deterministic.min()),mixed=int((ticks.max(-1)<Q).sum()))
    return selected,nominal,details
