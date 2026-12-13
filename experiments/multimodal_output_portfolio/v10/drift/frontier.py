"""Exact expectations over a finite family of conditional generation distributions."""
from residual import (c, np, m, Path, json, sys, dataset, fit_bank, center, scale, LIMIT,
                      baseline, diff, stats, summary, NAMES, quantile)
from scipy.optimize import minimize,linprog
from math import sqrt

FACTORS=((0,0,0),(.25,0,0),(.5,0,0),(.75,0,0),(1.,0,0),
         (0,.5,.5),(0,1.,1.),(0,.5,0),(0,0,.5),
         (.25,.25,.25),(.5,.5,.5),(.75,.75,.75),(1.,1.,1.),
         (.5,.25,.25),(.75,.5,.5),(.625,.375,.375))
LOADINGS=(0.,1.,1.645)
NUM=len(FACTORS)


def prices(values,rho):
    """Maximizer of p dot values for p on the chi-squared ball about the uniform law."""
    n=len(values)
    if rho<0 or not np.all(np.isfinite(values)):raise ValueError('invalid stress request')
    ids=np.argsort(values)[::-1]
    budget=(1.+rho**2)/n
    p=np.zeros(n)
    for count in range(n,0,-1):
        idx=ids[:count]
        s=values[idx]
        centered=s-s.mean()
        norm=np.linalg.norm(centered)
        if 1./count>budget+1.e-12:break
        water=np.full(count,1./count)
        if np.ptp(s)>1.e-14:
            water+=centered*sqrt(max(0.,budget-1./count))/norm
        if min(water)<-1.e-13: continue
        p[idx]=np.maximum(water,0)
        p/=p.sum()
        assert n*p@p-1<=rho**2+1.e-10
        return p
    raise ArithmeticError("stress solver")


def coefficients(pred,goal,spread,w,amps=FACTORS):
    """Each column fixes one output mode and one amplitude. Innovation is uniform."""
    n=len(amps)
    k=len(spread[0])
    num=4*n*k
    code=np.repeat(np.arange(4),n*k)
    ids=np.r_[code, np.arange(4)]
    table=np.exp(-.25*(ids[:,None]!=ids[None,:]))
    gain=[np.ones(num)]
    for j in range(1,4):
        unique,which=np.unique([amp[j-1] for amp in amps],return_inverse=True)
        # Group exact duplicate media columns before forming the cross-kernel.
        out=pred[j][:,None,None,:]+unique[None,:,None,None]*spread[j].transpose(1,0,2)[:,None]
        out=np.rint(255*out.clip(0.,1.))/255
        out=out.reshape(-1,out.shape[-1])
        z=np.concatenate([out,goal[j]])
        rel=np.arange(len(out)).reshape(4,len(unique),k)[:,which].ravel()
        index=np.r_[rel,len(out)+np.arange(4)]
        dist=c.distance(z[None],w[j],j)[0]
        table*=np.exp(-.25*dist)[np.ix_(index,index)]
        gain.append(np.exp(-dist[rel,len(out)+code]))
    kernel=table[:num,:num].reshape(4*n,k,4*n,k).mean((1,3))
    cross=table[:num,num:].reshape(4*n,k,4).mean((1,2))
    exact=float(table[num:,num:].mean())
    matrix=kernel-cross[:,None]-cross[None,:]+exact
    g=np.column_stack(gain)
    risk=np.exp(m.ETA*(1.-.15*g.sum(1)-.4*g.prod(1))).reshape(4*n,k).mean(1)
    return matrix,risk,cross,exact


def build(train,bag,spec,bank):
    actors,x,y,_=bag
    means=center(train,x,spec)
    w=scale(train)
    rows=[coefficients(p,t,bank,w) for p,t in zip(zip(*means),zip(*y),strict=True)]
    return (actors,*[np.asarray(group) for group in zip(*rows)])


def stats_for(table,u):
    a,h,mom,cross,truth=table
    dist=h@u@u
    mix=cross@u
    rows=np.column_stack([dist,mom@u,dist+2*mix-truth,mix,truth])
    return rows,c.average(rows,a)


def aggregate(table,common):
    a,h,mom=table[:3]
    if common:
        h=h.reshape(len(a),4,NUM,4,NUM).mean((1,3))
        mom=mom.reshape(len(a),4,NUM).mean(1)
    gram=c.average(h,a)
    assert np.linalg.eigvalsh(gram).min()>-1.e-10
    return gram,c.average(mom,a).mean(0)


def stressed(gram,u,rho):
    vals=gram@u
    p=prices(vals@u,rho)
    d=p@vals
    return float(d@u),2*d,p


def solution(gram,risk,k,rho,criterion,ce_cap):
    """Separate convex programs and a feasible tangent-price lower bound."""
    n=len(risk)
    eq=np.repeat(np.eye(k),n//k,axis=1)
    mass=np.ones(k)/k
    base=np.zeros(n)
    base[::n//k]=1./k
    diffuse=np.zeros(n)
    diffuse[12::n//k]=1./k
    def f(w):return stressed(gram,w,rho)
    if criterion=='protect_ce':
        limit=ce_cap
        obj=lambda w:f(w)[:2]
        cost=lambda w:(float(w@risk),risk)
        start=base
    elif criterion=='protect_h':
        limit=LIMIT
        cost=lambda w:f(w)[:2]
        obj=lambda w:(float(w@risk),risk)
        start=diffuse
    else:
        raise ValueError("invalid criterion")
    assert cost(start)[0]<limit-1.e-8
    result=minimize(lambda w:obj(w)[0],start,jac=lambda w:obj(w)[1],bounds=[(0.,1./k)]*n,
                 constraints=[dict(type="eq",fun=lambda w:eq@w-mass,jac=lambda w:eq),
                              dict(type="ineq",fun=lambda w:limit-1.e-10-cost(w)[0],jac=lambda w:-cost(w)[1])],
                 method="SLSQP",options=dict(ftol=1.e-12,maxiter=1600))
    u=np.maximum(result.x,0.).reshape(k,-1)
    u=(u/u.sum(1,keepdims=True)/k).ravel()
    if cost(u)[0]>limit:
        u=(1.-1.e-7)*u+1.e-7*start
    y,dy=obj(u)
    z,dz=cost(u)
    assert z<=limit and np.max(abs(eq@u-mass))<1.e-12
    dual=linprog(np.r_[-mass,limit+u@dz-z],A_ub=np.c_[eq.T,-dz],b_ub=dy,
                 bounds=[(None,None)]*k+[(0.,None)],method="highs")
    assert dual.success
    price=max(0.,float(dual.x[-1]))
    lower=y-dy@u+price*(z-limit-dz@u)+(dy+price*dz).reshape(k,-1).min(1).mean()
    assert -1.e-9<y-lower<1.e-5,(y,lower,result.message)
    high,_,p=f(u)
    return dict(success=bool(result.success),iterations=int(result.nit),
        high=high,h_mean=float(u@gram.mean(0)@u),ce=float(np.log(u@risk)/m.ETA),rho=rho,
        support=int((u>1.e-9).sum()),cost=float(z),objective=float(y),limit=float(limit),
        gap=float(y-lower),price=price,lower=float(lower),max_actor_weight=float(p.max()),
        weights=(np.tile(u,4)/4 if k==1 else u).tolist())


def spec_bank(train,lock):
    spec=tuple(lock["centers"][lock["selected"]][0])
    return spec,fit_bank(train,spec)


def develop(bags,lock):
    tr,dev=bags[:2]
    spec,bank=spec_bank(tr,lock)
    table=build(tr,dev,spec,bank)
    old,_=baseline(tr,dev)
    cap=float(old[:,1].mean())
    result=dict(cap=cap,cap_ce=float(np.log(cap)/m.ETA),plans={},amplitudes=FACTORS)
    for common in (False,True):
        gram,objective=aggregate(table,common)
        k=1 if common else 4
        for loading in (LOADINGS if not common else [LOADINGS[-1]]):
            for criterion in ('protect_ce','protect_h'):
                if common and criterion=='protect_h': continue
                name=criterion+"_"+str(loading)+("_common" if common else "")
                result["plans"][name]=solution(gram,objective,k,loading/sqrt(len(gram)-1),criterion,cap)
    return result


def evaluate(bags,lock,etude):
    tr=bags[0]
    spec,bank=spec_bank(tr,lock)
    result={}
    for label,bag in zip(NAMES,bags[1:],strict=True):
        tab=build(tr,bag,spec,bank)
        learned,shared=baseline(tr,bag)
        out={}
        for key,cfg in etude["plans"].items():
            probs=np.asarray(cfg["weights"])
            assert abs(probs.reshape(4,-1).sum(1)-.25).max()<1.e-10
            values,rows=stats_for(tab,probs)
            summary1=stats(values,rows)
            out[key]=dict(mean=summary1["mean"],above=summary1["out_of_range"],
                         actor_above=summary1["actors_above"],limit95=summary1["h95"])
            if key in ('protect_ce_1.645','protect_h_1.645'):
                out[key].update(vs_v9=diff(rows,learned),vs_shared=diff(rows,shared),
                                h_interval=summary1["h_interval"],ce_interval=summary1["ce_interval"])
            if label=='dev':
                assert abs(summary1["mean"][0]-cfg["h_mean"])<1.e-12
                assert abs(summary1["mean"][1]-cfg["ce"])<1.e-12
        result[label]=out
    return result


if __name__=="__main__":
    bags=dataset(*map(Path,sys.argv[1:3]))
    lock=json.loads(Path("development.json").read_text())
    out=develop(bags,lock) if len(sys.argv)==3 else evaluate(bags,lock,json.loads(Path(sys.argv[3]).read_text()))
    print(json.dumps(out,allow_nan=False))

