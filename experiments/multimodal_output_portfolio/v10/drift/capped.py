"""Optimize labels and bounded residual probabilities. No media leaves the scoring host."""
from frontier import (stressed,linprog,minimize,prices,stats_for,NAMES,summary,diff,stats,
                      baseline,sqrt)
from local_center import (c,m,np,sys,Path,json,dataset,scale,local_mean,residual_bank,K,select)
from residual import LIMIT

ANCHOR=(1.,0.,0.)
ACTIONS=(ANCHOR,(.625,.375,.375),(1.,1.,1.))
RESIDUES=8
N=1+len(ACTIONS)*K
NC=4*N
MODE=np.repeat(np.arange(4),N)


def constraints():
    a=np.repeat(np.eye(4),N,axis=1)
    bound=np.zeros((4*K,NC))
    for i in range(4):
        for v in range(K):
            bound[i*K+v,i*N+1+v:(i+1)*N:K]=1
    return a,np.ones(4)/4,bound,np.full(4*K,1./(4*RESIDUES))


A,B,C,D=constraints()


def matrix(means,targets,spread,w):
    ids=np.r_[MODE,np.arange(4)]
    table=np.exp(-.25*(ids[:,None]!=ids[None,:]))
    gain=[np.ones(NC)]
    for j in range(1,4):
        out=np.concatenate([means[j][:,None]]+[means[j][:,None]+
                    amp[j-1]*spread[j].transpose(1,0,2) for amp in ACTIONS],1)
        out=np.rint(255*out.clip(0.,1.))/255
        z=np.vstack([out.reshape(NC,-1),targets[j]])
        dist=c.distance(z[None],w[j],j)[0]
        table*=np.exp(-.25*dist)
        gain.append(np.exp(-dist[np.arange(NC),NC+MODE]))
    cross=table[:NC,NC:].mean(1)
    exact=table[NC:,NC:].mean()
    h=table[:NC,:NC]-cross[:,None]-cross[None,:]+exact
    g=np.column_stack(gain)
    return h,np.exp(m.ETA*(1.-.15*g.sum(1)-.4*g.prod(1))),cross,exact


def build(tr,bag,spec):
    a,x,y,_=bag
    bank=residual_bank(tr,spec)
    pred=local_mean(tr,x,spec)
    w=scale(tr)
    rows=[matrix(p,t,bank,w) for p,t in zip(zip(*pred),zip(*y),strict=True)]
    return (a,*[np.asarray(g) for g in zip(*rows)])


def vertices(t):
    """Exact linear minimum on the product of capped sets without normalization errors."""
    plan=np.zeros(NC)
    for mode in range(4):
        i=mode*N
        z=t[i+1:i+N].reshape(len(ACTIONS),K)
        best=z.argmin(0)
        charges=z.min(0)
        take=[j for j in np.argsort(charges)[:RESIDUES] if charges[j]<t[i]]
        for j in take:
            plan[i+1+best[j]*K+j]=1./(4*RESIDUES)
        plan[i]=.25-len(take)/(4*RESIDUES)
    return plan


def solve(gram,risk,cap,criterion):
    rho=1.645/np.sqrt(len(gram)-1)
    def f(w): return stressed(gram,w,rho)
    base=np.zeros(NC)
    base[::N]=.25
    diffuse=np.zeros((4,N))
    diffuse[:,-K:]=1./(4*K)
    if criterion=="protect_h":
        limit=LIMIT
        cost=lambda w:f(w)[:2]
        obj=lambda w:(float(risk@w),risk)
        start=diffuse.ravel()
    else:
        limit=cap*np.exp(m.ETA*(.01 if criterion=="allow01" else 0.))
        cost=lambda w:(float(risk@w),risk)
        obj=lambda w:f(w)[:2]
        start=base
    if cost(start)[0]>=limit-1.e-8:
        if criterion!="protect_h":
            start=vertices(risk)
        else:
            raise ArithmeticError("diffuse point does not attain cap")
    assert cost(start)[0]<limit
    result=minimize(lambda u:obj(u)[0],start,jac=lambda u:obj(u)[1],bounds=[(0,.25)]*NC,
            constraints=[dict(type='eq',fun=lambda u:A@u-B,jac=lambda u:A),
                         dict(type='ineq',fun=lambda u:D-C@u,jac=lambda u:-C),
                         dict(type='ineq',fun=lambda u:limit-1.e-9-cost(u)[0],jac=lambda u:-cost(u)[1])],
            method='SLSQP',options=dict(maxiter=800,ftol=1.e-12))
    u=np.maximum(result.x,0.)
    u=(u.reshape(4,-1)/((A@u)*4)[:,None]).ravel()
    # Blend the start back in to put all residual caps on the interior.
    u=(1.-1.e-8)*u+1.e-8*start
    y,dy=obj(u)
    z,dz=cost(u)
    assert np.max(abs(A@u-B))<1.e-12 and np.max(C@u-D)<=0. and z<=limit
    lp=linprog(np.r_[-B,D,limit+u@dz-z],A_ub=np.c_[A.T,-C.T,-dz],b_ub=dy,
           bounds=[(None,None)]*4+[(0.,None)]*(len(D)+1),method="highs")
    assert lp.success
    price=max(0.,float(lp.x[-1]))
    t=dy+price*dz
    lower=y+price*(z-limit)+t@(vertices(t)-u)
    assert -1.e-9<y-lower<1.e-5,(y,lower,result.message)
    hi,_,p=f(u)
    return dict(success=bool(result.success),iterations=int(result.nit),h=float(u@gram.mean(0)@u),
          ce=float(np.log(risk@u)/m.ETA),high=hi,rho=rho,price=price,lower=float(lower),objective=float(y),
          gap=float(y-lower),cost=z,limit=limit,support=int((u>1.e-9).sum()),
          weights={int(i):float(v) for i,v in enumerate(u) if v>1.e-13})


def compact(row):
    u=np.zeros(NC)
    for k,v in row['weights'].items():
        u[int(k)]=v
    # Any sub-1e-13 entries discarded in the report return to the deterministic atom.
    u[::N]+=B-A@u
    assert np.max(C@u-D)<=1.e-12 and u.min()>=-1.e-12
    return u


def fit(bags,selection):
    tr,dev=bags[:2]
    cap=float(baseline(tr,dev)[0][:,1].mean())
    report={"cap":cap,"laws":{}}
    for mode,spec in [('base',['baseline','baseline']),('local',selection["spec"])]:
        a,h,mom=build(tr,dev,spec)[:3]
        gram=c.average(h,a)
        risk=c.average(mom,a).mean(0)
        assert np.linalg.eigvalsh(gram).min()>-1.e-10
        for criterion in ('protect_ce','protect_h','allow01'):
            rec=solve(gram,risk,cap,criterion)
            rec.update(spec=spec)
            report['laws'][mode+'_'+criterion]=rec
    return report


def assess(bags,lock):
    tr=bags[0]
    out={}
    for key,bag in zip(NAMES,bags[1:],strict=True):
        old,shared=baseline(tr,bag)
        out[key]={}
        cache={}
        for tag,plan in lock["laws"].items():
            spec=tuple(plan["spec"])
            if spec not in cache:
                cache[spec]=build(tr,bag,spec)
            values,rows=stats_for(cache[spec],compact(plan))
            rec=stats(values,rows)
            out[key][tag]=dict(mean=rec["mean"],above=rec["out_of_range"],actors_above=rec["actors_above"],
                          limit95=rec["h95"],vs_v9=diff(rows,old))
            if tag.startswith("local"):
                out[key][tag].update(h_interval=rec["h_interval"],vs_shared=diff(rows,shared))
            if key=='dev':
                assert np.max(abs(np.array(summary(rows))-[plan['h'],plan['ce']]))<1.e-10
    return out


if __name__=="__main__":
    bags=dataset(*map(Path,sys.argv[1:3]))
    out=(fit(bags,json.loads(Path('local_selection.json').read_text())) if len(sys.argv)==3
         else assess(bags,json.loads(Path(sys.argv[3]).read_text())))
    print(json.dumps(out,allow_nan=False))

