"""Multi-output conditional least squares, gradient and exact per-column candidate gains."""
from dataclasses import dataclass

import numpy as np
from scipy.linalg import cho_factor,cho_solve
from scipy.optimize import minimize
from scipy.special import expit

from ..amplitude import optimizer as opt
from ..amplitude.signals import check
from ..profile_edit.train import mark,duration,menu

RIDGE=4.
PENALTY=.25
SCHEDULE=(2.,1.,.5,.25,.125)


def ridge(z,y,weight=None):
    a=z if weight is None else z*weight[:,None]
    g=a.T@z
    b=a.T@y
    g.flat[::len(g)+1]+=RIDGE
    return cho_solve(cho_factor(g,lower=True),b)


def objective(z,y,w,theta):
    return float(np.sum((z@w-y)**2)+RIDGE*np.sum(w*w)+PENALTY*np.sum(theta*theta))


def hidden(x,theta):
    return opt.augment(x.transform(theta)[0])


def conditional(x,y,theta):
    h,p=x.transform(theta)
    z=opt.augment(h)
    w=ridge(z,y)
    diff=z@w-y
    loss=float(np.sum(diff**2)+RIDGE*np.sum(w*w)+PENALTY*np.sum(theta*theta))
    u=(diff@w[:-1].T)*p*(1-p)*(x.state-x.x)
    partial=[np.sum(a*u,axis=0) for a in x.channels()]+[u.sum(axis=0)]
    return loss,2*(np.column_stack(partial)+PENALTY*theta),w


def gains(gram,rhs,index,cross,diag,targets,options):
    subset=np.arange(len(gram))!=index
    reduced=gram[np.ix_(subset,subset)]
    factors=cho_factor(reduced,lower=True)
    b=cross[subset]
    coeff=cho_solve(factors,b)
    residual=targets-coeff.T@rhs[subset]
    q=diag-np.einsum("ij,ij->j",b,coeff)
    check(np.min(q)>RIDGE-1e-6)
    return np.einsum("ij,ij->i",residual,residual)/q-PENALTY*np.sum(options**2,axis=1)


@dataclass
class Model:
    theta:np.ndarray
    w:np.ndarray
    info:dict

    def logits(self,x):
        return hidden(x,self.theta)@self.w


def direct(x,y):
    start=mark()
    d=x.x.shape[1]
    theta=np.zeros((d,5))
    z=hidden(x,theta)
    w=ridge(z,y)
    initial=loss=objective(z,y,w,theta)
    target=.99*initial
    first=None
    gaps=[]
    passes=[]
    calls=changed=0
    paths=menu(True)
    for step in SCHEDULE:
        gram=z.T@z+RIDGE*np.eye(d+1)
        rhs=z.T@y
        for j in range(d):
            rows=np.flatnonzero(x.x[:,j]!=x.state[:,j])
            if len(rows)==0:
                continue
            options=theta[j]+step*paths
            mix=expit(x.design(j)[rows]@options.T)
            proposed=x.x[rows,j,None]+mix*(x.state[rows,j,None]-x.x[rows,j,None])
            previous=z[rows,j,None]
            delta=proposed-previous
            cross=gram[:,j,None]+z[rows].T@delta
            diag=gram[j,j]+np.sum(delta*(proposed+previous),axis=0)
            targets=rhs[j]+delta.T@y[rows]
            scores=gains(gram,rhs,j,cross,diag,targets,options)
            calls+=len(options)
            pick=int(np.flatnonzero(scores.max()-scores<=1.e-8)[0])
            if scores[pick]<=scores[0]+1.e-10:
                continue
            theta[j]=options[pick]
            z[rows,j]=proposed[:,pick]
            gram[:,j]=gram[j,:]=cross[:,pick]
            gram[j,j]=diag[pick]
            rhs[j]=targets[pick]
            loss-=float(scores[pick]-scores[0])
            changed+=1
            if first is None and loss<=target:
                exact=objective(z,y,ridge(z,y),theta)
                check(abs(exact-loss)<1e-6)
                if exact<=target:
                    first=dict(loss=exact,candidates=calls,accepted=changed,**duration(start))
        w=ridge(z,y)
        actual=objective(z,y,w,theta)
        gaps.append(abs(loss-actual))
        check(gaps[-1]<1e-6 and actual<=(passes[-1] if passes else initial)+1e-6)
        loss=actual
        passes.append(loss)
    total=duration(start)
    check(np.allclose(z,hidden(x,theta),rtol=0.,atol=1e-13))
    return Model(theta,w,dict(initial=initial,target=target,loss=loss,total=total,first=first,
                              passes=passes,drift=max(gaps),candidates=calls,changes=changed))


def backprop(x,y):
    start=mark()
    cur={}
    steps=[]
    def fun(flat):
        loss,grad,w=conditional(x,y,flat.reshape((-1,5)))
        cur.update(theta=flat.copy(),w=w,loss=loss)
        cur.setdefault("initial",loss)
        return loss,grad.ravel()
    def accepted(flat):
        check(np.array_equal(cur["theta"],flat))
        steps.append(dict(loss=cur["loss"],accepted=len(steps)+1,**duration(start)))
    result=minimize(fun,np.zeros(x.x.shape[1]*5),jac=True,method="L-BFGS-B",callback=accepted,
                    options={"maxiter":50,"ftol":1.e-11,"gtol":1.e-8})
    if not np.array_equal(result.x,cur["theta"]):
        fun(result.x)
    total=duration(start)
    initial=cur["initial"]
    target=initial*.99
    first=next((q for q in steps if q["loss"]<=target),None)
    return Model(result.x.reshape((-1,5)),cur["w"],
                 dict(initial=initial,target=target,loss=cur["loss"],total=total,first=first,
                      status=int(result.status),backwards=int(result.nfev),accepted=len(steps)))
