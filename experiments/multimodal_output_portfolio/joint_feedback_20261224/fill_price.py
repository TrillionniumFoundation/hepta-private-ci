"""An independent supporting-price test for late rebalancing, conditional on confirmed inventory."""
import json
import numpy as np
from fill_opt import Fill,tasks,C,require,account
from stop_price import digest,write


def split(q,nu,H,a,b):
    # Free subgradients on (near-)ties, chosen by the conditional first-order LP.
    from scipy.optimize import linprog
    diff=q-q.min(1,keepdims=True)
    mask=diff<=1.e-8
    if mask.sum()==len(q):
        return nu[:,None]*(.125+.5*mask),0.
    n=len(q)
    i,m=np.nonzero(mask)
    slopes=-2*(H[:,:,0]*a+H[:,:,1]*b+H[:,:,2])
    price=C/4096.
    base=nu@(slopes/8-price)
    # Scale by conditional mass to make feasibility tests insensitive to rare paths.
    total=nu.sum()
    base/=total
    mat=(np.eye(4)[m]*slopes[i,m,None]).T
    cap=15.-a@C
    obj=np.r_[diff[i,m]-b@mat,cap,1.-a]
    A=np.c_[mat,-C,-np.eye(4)]
    E=np.c_[np.eye(n)[:,i],np.zeros((n,5))]
    res=linprog(obj,A_ub=A,b_ub=-base,A_eq=E,b_eq=.5*nu/total,bounds=(0,None),
            method='highs',options=dict(primal_feasibility_tolerance=1.e-10,
                                   dual_feasibility_tolerance=1.e-10))
    require(res.success,'head price')
    part=np.zeros_like(q)
    part[i,m]=np.maximum(0.,res.x[:-5])
    mass=part.sum(1)
    require(mass.min()>0,'subgradient')
    part*=.5*nu[:,None]/mass[:,None]
    return nu[:,None]/8+part,float((part*diff).sum())


def project(coef,linear,upper,cap):
    # Minimize 1/2 * D b^2 + (H + lambda*c) b over the box.
    require(np.min(coef)>=0 and np.min(upper)>=-1.e-10 and cap>=-1.e-10,'domain')
    upper=np.maximum(0.,upper)
    cap=max(0.,cap)
    def plan(price):
        h=linear+price*C
        z=np.zeros(4)
        nz=coef>0.
        z[nz]=-h[nz]/coef[nz]
        require((h[~nz]>=0.).all(),'zero direction costs')
        return z.clip(0.,upper)
    x=plan(0.)
    if x@C<=cap:
        return x,0.
    low=0.
    high=float(max(0.,np.max(-linear/C)))+1.
    for _ in range(72):
        mid=(low+high)/2
        if plan(mid)@C>cap:
            low=mid
        else:
            high=mid
    return plan(high),high


def test(task,x):
    require(task.mode=='full','price domain')
    value,nu,_,q,_,u=task.assess(x)
    a,b=task.extract(x)
    mask=q==q.min(1,keepdims=True)
    errors=[]
    indices=task.charge.astype(bool)
    alternative=b.copy()
    prices=[]
    dual=[]
    slack=[]
    distances=[]
    curvature=[]
    for k in range(4):
        for j in (0,1):
            pick=(task.last==k)&(task.confirm==j)&indices
            require(pick.any(),'observed')
            first=a[pick][0]
            last=b[pick][0]
            require(np.all(first==a[pick]) and np.all(last==b[pick]),'observable')
            H=task.q[pick,:,1,:]
            alpha,error=split(q[pick],nu[pick],H,first,last)
            errors.append(error)
            D=2*(alpha*H[:,:,1]).sum(0)
            linear=2*(alpha*(H[:,:,0]*first+H[:,:,2])).sum(0)+nu[pick].sum()*C/4096.
            residual=15.-C@first
            upper=1.-first
            trial,lam=project(D,linear,upper,residual)
            alternative[pick]=trial
            # Valid dual upper even if lambda and its maximizing vector are approximate.
            def frozen(z):
                return -.5*D@z**2-linear@z
            gap=frozen(trial)+lam*(residual-C@trial)-frozen(last)
            require(gap>=-1.e-12,'conditional optimum')
            dual.append(max(0.,gap))
            curvature.append(.5*float(D@(trial-last)**2))
            slack.append(float(abs(lam*(residual-C@trial))))
            prices.append(lam)
            distances.append(float(abs(trial-last).max()))
    row,_=account(task,a,alternative)
    new=row['ce' if task.risks[0] else 'mean']
    require(new-value<=sum(dual)+sum(errors)+1.e-11 and sum(curvature)<=sum(dual)+1.e-11,'conditional gap')
    ordered=np.sort(q,axis=1)
    return dict(maximum=max(distances),active=int(sum(p>0 for p in prices)),branches=len(prices),
        gaps=float(sum(dual)+sum(errors)),split_error=float(sum(errors)),weighted=float(sum(curvature)),actual=float(new-value),
        complementarity=max(slack),ties=int(np.count_nonzero(mask.sum(1)>1)),
        margin=float(np.min(ordered[:,1]-ordered[:,0])))


def run(train,receipt,models,freeze,out):
    data=json.loads(freeze.read_bytes())
    require(digest(receipt)==data['source'] and
         digest(train/'training.npz')==json.loads(receipt.read_bytes())['training'],'training')
    rows={}
    with np.load(train/'training.npz',allow_pickle=False) as d:
        for k,(view,eta,risk,mode) in tasks():
            if mode!='full':
                continue
            path=models/(k+'.npy')
            require(digest(path)==data['models'][k]['file'],'controls')
            x=np.load(path,allow_pickle=False)
            rows[k]=test(Fill(d['q'],d['w'],d[view],view,eta,risk,mode),x)
    write(out,dict(source=digest(freeze),models=rows))
