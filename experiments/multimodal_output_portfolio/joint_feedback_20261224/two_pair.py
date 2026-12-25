"""Two predictable exposures per signal. Keep both row and column margins."""
from fluid import (Portfolio,Law,Book,DESIGN,DEN,solve,require,np,torch,read,check_sources,
                   Path,dump,digest,initialize,codebook,time)
from fluid_fit import performance


class Pairs(Portfolio):
    def __init__(self,book,i):
        u=Portfolio(book,i)
        self.__dict__.update(vars(u))
        self.diagonal=u
        self.half=u.n
        self.n=2*u.n
        self.axis=np.zeros((3,4),dtype=np.int64)
        for t,order in enumerate(book.net.permute):
            self.axis[t,list(order[2:])]=1
            for k in (0,1):
                z=u.d[:,t,self.axis[t]==k]
                require(not z.sum(1).any(),"opposing pair")
        self.map=np.concatenate((u.map,u.map+self.half),1)
        self.where=self.node[:,:,None]+self.axis[None,:,:]*self.half
        self.jac=np.concatenate([u.jac*(self.axis.T==k) for k in (0,1)],-1)
        require(np.array_equal(self.jac[...,:3]+self.jac[...,3:],u.jac),"same instrument on diagonal")
        table=set()
        for j,t,m in np.argwhere(self.old+self.d<0):
            table.add((int(self.where[j,t-1,m]),int(self.where[j,t,m]),int(-self.d[j,t,m]),
                       int(-self.d[j,t-1,m]),int(self.old[j,t,m])))
        self.edges=sorted(table)
        self.A=np.zeros((len(table),self.n))
        self.b=np.zeros(len(table))
        for j,(r,s,a,c,b) in enumerate(self.edges):
            self.A[j,r],self.A[j,s],self.b[j]=-c/a,1.,b/a
        v=np.zeros(self.n,dtype=np.int64)
        np.maximum.at(v,self.where,abs(self.d[:,:3]))
        require(np.array_equal(v[self.where],abs(self.d[:,:3])),"public magnitudes")
        self.amount=v

    def real(self,x):
        z=self.old.astype(float)
        shift=self.d[:,:3]*x[self.where]
        z[:,:3]+=shift
        z[:,1:]-=shift
        return z

    def feasible(self,x):
        x=np.clip(x,0.,1.)
        for t in (1,2):
            for i,j,a,c,b in self.edges:
                if self.cut[t]<=j%self.half<self.cut[t+1] and x[j]*a>b+c*x[i]-1.e-7:
                    x[j]=max(0.,min(x[j],(b+c*x[i]-1.e-7)/a))
        require(self.real(x).min()>=-2.e-9,"feasible")
        return x

    def settle(self,x,den=DEN):
        require(np.isfinite(x).all() and ((x>=0.)&(x<=1.)).all() and 1<=den<=DEN,"domain")
        nominal=(x*den).astype(np.int64)
        z=nominal.copy()
        cap=self.old.copy()
        for t in range(3):
            d=self.d[:,t]
            require(cap[:,t].min()>=0,"reset")
            lim=np.where(d>=0,den,((1+cap[:,t])*den-1)//np.maximum(1,-d))
            np.minimum.at(z,self.where[:,t],lim)
            shift=np.sign(d)*((z[self.where[:,t]]*abs(d))//den)
            cap[:,t]+=shift
            cap[:,t+1]-=shift
        require(cap.min()>=0 and z.min()>=0 and (z<=nominal).all()
                and all(np.array_equal(cap.sum(t),self.old.sum(t)) for t in (1,2)),"integer margins")
        return z,cap


def estimate(p,row):
    result={}
    scores={}
    for k in ("constant","recursive"):
        x0=np.tile(row["controls"][k]["x"],2)
        diagonal=performance(p,p.real(x0))
        require(all(abs(diagonal[f]-row["scores"][k][f])<1.e-12 for f in ("recursive","constant")),
                "diagonal parity")
        obj=p.objective(k=="recursive")
        x,proof,hist=solve(obj,x0,(1.e-4,1.e-7),220)
        words,cap=p.settle(x)
        s=performance(p,p.real(x))
        t=performance(p,cap)
        require(s[k]>=diagonal[k]-1.e-12 and abs(proof["value"]-s[k])<2.e-12 and
                t[k]<=proof["bound"]+1.e-12, "comparison")
        scores[k]=s
        scores[k+"_integer"]=t
        result[k]=dict(x=x.tolist(),settled=words.tolist(),repairs=int((words!=(x*DEN).astype(int)).sum()),
                       unequal=int((words[:p.half]!=words[p.half:]).sum()),history=hist,
                       proof=proof,difference=t[k]-s[k])
    return dict(controls=result,scores=scores,edges=len(p.edges),dimension=p.n)


@torch.no_grad()
def fit():
    dest=Path("two-training.json")
    require(not dest.exists(),"new")
    start=time.monotonic()
    data=read("fluid-training.json")
    check_sources(data)
    net,panel,_=initialize(False)
    book=Book(net,panel,Law(panel.tree))
    require(codebook(panel)==data["codes"] and len(data["reports"])==len(DESIGN),"prefixes")
    rows=[]
    for i,z in enumerate(data["reports"]):
        p=Pairs(book,i)
        v=estimate(p,z)
        rows.append(v)
        print(i,[(v["controls"][k]["history"][-1]["status"],v["controls"][k]["unequal"],
                  v["scores"][k][k]-z["scores"][k][k]) for k in ("constant","recursive")],
              round(time.monotonic()-start,2),flush=True)
    names=("TWO_PAIR.md","two_pair.py","fluid-training.json","fluid_fit.py","fluid.py",
           "tree_policy.py","tree_risk.py")
    dump(dest,dict(n=book.law.n,codes=data["codes"],dates=data["dates"],denominator=DEN,reports=rows,
                   sources={k:digest(k) for k in names},seconds=time.monotonic()-start))


if __name__=="__main__":
    fit()
