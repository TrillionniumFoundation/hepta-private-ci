"""Cross-criterion regret bound from a shared feasible policy and a joint upper tangent."""
from fluid import (np,time,torch,Law,Book,Portfolio,der,linbound,BASE,inverse,utility,require,
                   Path,solve,read,check_sources,initialize,digest,dump)
from fluid_curve import credit,propagate

LABELS=("constant","recursive")
PAD=2.e-10


class Combined:
    def __init__(self,p):
        self.p=p
        self.criteria=[p.objective(m) for m in (False,True)]

    def calc(self,x,tau):
        a,g=self.criteria[0].calc(x,tau)
        b,h=self.criteria[1].calc(x,tau)
        return .5*(a+b),.5*(g+h)

    def terms(self,x,tau):
        p=self.p
        state=p.c+np.einsum("ntmk,nk->ntm",p.jac,x[p.map])
        z=state**2
        z[:,:,0]=-np.log(state[:,:,0])
        e=z/p.book.scale
        top=e.max(-1)
        y=1.-e.sum(-1)/8.-top/2.-p.fee
        partial=2.*state
        partial[:,:,0]=-1./state[:,:,0]
        w=(e==top[...,None]).astype(float) if not tau else np.exp(np.maximum(-745.,(e-top[...,None])/tau))
        w/=w.sum(-1,keepdims=True)
        v=total=simple=0.
        adj=np.zeros_like(y)
        for obj in self.criteria:
            value,vals,radius,error=credit(obj,x,tau)
            v+=.5*value
            q,_=obj.backward(vals)
            adj+=.5*q*der(y,obj.beta_row)
            total+=.5*propagate(obj,vals,radius,error,0.)[0]
            orig,slack=obj.backward(vals,False)
            simple+=.5*(sum(slack)+float((orig*der(y,obj.beta_row)*
                         .5*np.maximum(0.,top-(e*w).sum(-1))).sum()))
        return v,e,y,partial,w,adj,total,simple

    def support(self,x,tau):
        v,e,y,de,w,m,s,old=self.terms(x,tau)
        p=self.p
        coeff=-(.125+.5*w)*m[...,None]*de/p.book.scale
        local=np.einsum("ntm,ntmk->nk",coeff,p.jac)
        g=np.bincount(p.map.ravel(),local.ravel(),minlength=p.n)
        delta,err,dual=linbound(g,x,p.A,p.b)
        return dict(value=v,upper=v+delta+s+PAD,plain=v+delta+old+PAD,error=s,linear=delta,
                    dual=dual.tolist(),dual_residual=err,pad=PAD,temperature=tau)

    def proof(self,x,tau):
        return min((self.support(x,t) for t in (0.,tau)),key=lambda v:v["upper"])


def comparison(p,row,stages=(1.e-6,1.e-8)):
    obj=Combined(p)
    endpoints=np.array([row["controls"][k]["x"] for k in LABELS])
    own=[float(utility(row["scores"][k][k],BASE)) for k in LABELS]
    lower=.5*sum(own)-PAD
    q=endpoints.mean(0)
    warm=obj.proof(q,1.e-7)
    x,z,h=solve(obj,q,stages,160)
    if warm["upper"]<z["upper"]:
        x,z=q,warm
    require(p.real(x).min()>=-2.e-9,"shared feasible")
    check=max(obj.calc(a,0.)[0] for a in (*endpoints,q,x))
    require(z["upper"]>=check and z["plain"]>=check,"upper consistency")
    sep=lower-z["upper"]
    upper_own=[float(inverse(v,BASE)) for v in own]
    counter=[float(inverse(2.*z["upper"]-other+PAD,BASE)) for other in own[::-1]]
    regret=[a-b-2.*PAD for a,b in zip(upper_own,counter)]
    return dict(x=x.tolist(),history=h,proof=z,baseline=warm["upper"],lower=lower,own=own,
                separation=sep,regret=regret,conservative_ce=2.*max(0.,sep)/(1.+BASE),
                resolved=bool(sep>0.),checked=check)


@torch.no_grad()
def run():
    clock=time.monotonic()
    out=Path("fluid-separation.json")
    require(not out.exists(),"fresh")
    net,panel,_=initialize(False)
    law=Law(panel.tree)
    book=Book(net,panel,law)
    lock=read("fluid-training.json")
    check_sources(lock)
    reports=[]
    for i,row in enumerate(lock["reports"]):
        p=Portfolio(book,i)
        item=comparison(p,row)
        reports.append(item)
        print(i,item["separation"],item["proof"]["linear"],round(time.monotonic()-clock,2),flush=True)
    names=("SEPARATE.md","fluid_separate.py","fluid-training.json","fluid.py","fluid_bound.py","fluid_curve.py")
    dump(out,dict(reports=reports,seconds=time.monotonic()-clock,sources={k:digest(k) for k in names}))


if __name__=="__main__":
    run()
