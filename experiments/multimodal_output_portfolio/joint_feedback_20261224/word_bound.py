"""Enclose every legal Q24 execution, including different truncation of the two simultaneous pairs."""
from fractions import Fraction
from fluid_interval import I, cat, stack
from fluid_enclose import Fixed, grad, V, BASE, packed
from fluid import (np,torch,time,Law,Book,initialize,DEN,linbound,require,read,digest,check_sources,Path,dump)
from two_pair import Pairs


class Separate(Fixed):
    def __init__(self,p,split):
        super().__init__(p)
        self.pairs=p
        self.split=split
        self.full=self.jac
        # Each scalar loss belongs to a single head. Its coefficient at a date
        # lives on exactly one exchange. Hence each marginal envelope is unchanged.
        a=[I(np.where(p.axis.T==k,self.full.l,0.),np.where(p.axis.T==k,self.full.h,0.)) for k in (0,1)]
        self.jac=cat(a,-1)
        self.map=self.map*2
        if not split:
            self.p=p.diagonal

    def point(self,x):
        if self.split:
            return super().point(x)
        require(len(x)==self.p.n and np.all((x>=0.)&(x<=1.)),"domain")
        for i,j,a,c,b in self.p.edges:
            require(a*Fraction(float(x[j]))<=b+c*Fraction(float(x[i])),"rational diagonal")
        return self.c+(self.full*I(x[self.p.map][:,None,None,:])).sum(-1)

    def linear(self,x,g):
        if self.split:
            return super().linear(x,g)
        p=self.pairs
        h=p.half
        approx=.5*g.l+.5*g.h
        _,_,mu=linbound(approx[:h]+approx[h:],x,p.A[:,:h]+p.A[:,h:],p.b)
        require(np.isfinite(mu).all() and np.all(mu>=0.), "dual")
        lhs=[g[j] for j in range(p.n)]
        b0=I(0.)
        for v,(i,j,a,c,b) in zip(mu,p.edges,strict=True):
            lhs[j]=lhs[j]-v
            lhs[i]=lhs[i]+I(v)*c/a
            b0=b0+I(v)*b/a
        reduced=stack(lhs,0)
        joint=reduced[:h]+reduced[h:]
        # If k>0 is a known magnitude, floor(k*j/M)/k - j/M is in [-width,0].
        # The largest attainable remainder is M-gcd(k,M). A zero pair can copy j/M.
        rem=DEN-np.gcd(DEN,p.amount)
        width=I(rem)/DEN/np.maximum(1,p.amount)
        worst=(width*(-reduced).maximum(0.)).sum()
        self.payment_remainder=float(worst.h)
        return (b0+joint.maximum(0.).sum()+worst-(g*np.tile(x,2)).sum()).checked()

    def actual(self,x,expected):
        words,amt=self.p.settle(x)
        require(np.array_equal(words,expected),"frozen word")
        c=self.pairs.amount
        if self.split:
            expanded=words
        else:
            expanded=np.tile(words,2)
        mag=(c*expanded)//DEN
        d=self.pairs.d[:,:3]
        z=np.sign(d)*mag[self.pairs.where]
        check=self.pairs.old.copy()
        check[:,:3]+=z
        check[:,1:]-=z
        require(np.array_equal(amt,check),"separate pair realization")
        y=self.reward(self.errors(self.state(amt)))
        return {k:packed(q.reduce(y)[0]) for q,k in zip(self.policies,("constant","recursive"))}


def example(p,fit,mixed,split):
    r=Separate(p,split)
    lower=[]
    reports={}
    for label,weights in (("constant",(1.,0.)),("recursive",(0.,1.)),("joint",(.5,.5))):
        if label!="joint":
            a=fit["controls"][label]
            x=np.asarray(a["x"])
            actual=r.actual(x,a["settled"])
            lower.append(actual[label][0])
        else:
            x=np.asarray(mixed["x"])
            actual=None
        t=r.support(x,weights,1.e-5)
        # The real diagonal pivot is not necessarily a Q24 action.
        t["rounding_allowance"]=0. if split else r.payment_remainder
        t["integer"]=actual
        if actual is not None:
            floor=V(I(actual[label][0]),BASE)
            t["integer_ce_gap"]=float((I(t["ce_upper"])-floor).h)
            require(t["integer_ce_gap"]>=0.,"integer incumbent")
        reports[label]=t
    sep=(I(lower[0])+lower[1])/2.-reports["joint"]["upper"]
    return dict(supports=reports,margin=float(sep.l),regret=float((2.*sep/(1.+BASE)).l),
                resolved=bool(sep.l>0.))


@torch.no_grad()
def run(split=False):
    from test_fluid_interval import platform
    dest=Path("two-word.json" if split else "fluid-word.json")
    require(not dest.exists(),"fresh")
    start=time.monotonic()
    net,panel,_=initialize(False)
    platform()
    book=Book(net,panel,Law(panel.tree))
    prefix="two" if split else "fluid"
    names=("TWO_PAIR.md","word_bound.py","two_pair.py","fluid_interval.py","fluid_enclose.py",
           "fluid.py","fluid_dual.py","test_fluid_interval.py",prefix+"-training.json",prefix+"-separation.json")
    a,b=[read(x) for x in names[-2:]]
    check_sources(a)
    check_sources(b)
    rows=[]
    for i,(f,m) in enumerate(zip(a["reports"],b["reports"],strict=True)):
        t=example(Pairs(book,i),f,m,split)
        rows.append(t)
        print(i,t["margin"],t["supports"]["joint"]["rounding_allowance"],time.monotonic()-start,flush=True)
    dump(dest,dict(rows=rows,split=split,seconds=time.monotonic()-start,
                   sources={k:digest(k) for k in names}))


if __name__=="__main__":
    import sys
    run(sys.argv[1:]==["split"])
