"""Outward verification on the real optimization defined by recorded binary coefficients."""
from fractions import Fraction
from fluid_interval import I, cat, stack, Groups
from fluid_dual import max_weights
from fluid import (np,torch,initialize,time,Law,Book,Portfolio,read,dump,Path,check_sources,
                   digest,require,linbound)

C=I(3)/5
W=I(7)/20
BASE=I(9)/20


def H(x):
    return ((x-C).sq()+W.sq()).sqrt()


def U(x,b):
    return x-b*(H(x)-W)


def V(z,b):
    v=z-C-b*W
    d=1.-b.sq()
    return C+(v+b*(v.sq()+d*W.sq()).sqrt())/d


def grad(y,b):
    return 1.-b*(y-C)/H(y)


def scale(y,b):
    return H(y)-b*(y-C)


def span(a,b):
    return I(a.l,b.h).checked()


def packed(x):
    x.checked()
    return [float(x.l),float(x.h)]


class Fixed:
    def __init__(self,p):
        self.p=p
        self.l=l=p.l
        self.group=[Groups(x) for x in l.tree.raw]
        self.b=p.book
        self.map=[Groups(g) for g in l.tree.raw[:3]]
        self.n=l.n
        self.mass=I(l.size[0])/l.n
        require((p.old.sum(1)<=self.b.ord).all() and (self.b.ord<2**50).all(),"support premise")
        self.c=self.state(p.old)
        axes=[]
        for t in range(3):
            change=np.zeros_like(p.old)
            change[:,t]=p.d[:,t]
            change[:,t+1]=-p.d[:,t]
            axes.append(self.state(p.old+change)-self.c)
        self.jac=stack(axes,-1)
        bounds=self.c+I(np.minimum(0.,self.jac.l),np.maximum(0.,self.jac.h)).sum(-1)
        floor=(I(self.b.base)+(63./64.)*I(np.minimum(0.,self.b.tilt.min(-1)))).l
        bounds.l[:,:,0]=np.maximum(bounds.l[:,:,0],floor)
        bounds.checked()
        self.pr=bounds[:,:,0]
        self.loss=self.errors(bounds)
        self.y=self.reward(self.loss)
        self.D0=(2.+(I(self.pr.h)/I(self.pr.l)).log())/self.b.scale[0]
        self.terms=cat([self.D0[...,None],4.*I(self.loss.h[...,1:])],-1)
        self.extra=I(self.loss.h.max(-1,keepdims=True))-I(self.loss.l)
        possible=self.loss.h>=self.loss.l.max(-1,keepdims=True)
        alt=(self.terms+self.extra).h
        self.D=I((self.terms.sum(-1)/8.+I(np.where(possible,alt,-np.inf).max(-1))/2.).h)
        self.policies=[Recursive(self,t) for t in (False,True)]

    def state(self,amount):
        b=self.b
        qty=I(amount)/b.ord
        prob=I(b.base)+63./64.*(I(b.tilt)*qty[self.l.leaf,None,:,0]).sum(-1)
        physical=I(b.init)-I(b.y[:,None])+(qty[:,:,1:]*I(b.delta)).cumsum(1)[self.l.leaf]
        return cat([prob[...,None],physical],-1)

    def errors(self,z):
        return (cat([-z[:,:,0].log()[...,None],z[:,:,1:].sq()],-1)/self.b.scale).checked()

    def reward(self,e):
        return (1.-e.sum(-1)/8.-e.max(-1)/2.-self.p.fee).checked()

    def point(self,x):
        require(len(x)==self.p.n and np.all((x>=0.)&(x<=1.)),"unit square")
        for i,j,a,c,b in self.p.edges:
            require(a*Fraction(float(x[j]))<=b+c*Fraction(float(x[i])),"rational feasibility")
        return self.c+(self.jac*I(x[self.p.map][:,None,None,:])).sum(-1)

    def linear(self,x,g):
        # Choose duals from a numerical LP. Check as arbitrary nonnegative real vectors.
        p=self.p
        guess=g.l*.5+g.h*.5
        _,_,dual=linbound(guess,x,p.A,p.b)
        require(len(dual)==len(p.edges) and np.min(dual,initial=0.)>=0., "nonnegative")
        lhs=[g[i] for i in range(p.n)]
        charge=I(0.)
        for m,(i,j,a,c,b) in zip(dual,p.edges,strict=True):
            lhs[j]=lhs[j]-m
            lhs[i]=lhs[i]+I(m)*c/a
            charge=charge+I(m)*b/a
        return (stack(lhs,0).maximum(0.).sum()+charge-(g*x).sum()).checked()

    def support(self,x,weights,window):
        z=self.point(x)
        e=self.errors(z)
        y=self.reward(e)
        de=cat([(-1./z[:,:,0])[...,None],2.*z[:,:,1:]],-1)
        v=I(0.)
        m=I(0.)
        for obj,a in zip(self.policies,weights,strict=True):
            if not a:
                continue
            base,adj=obj.sensitivity(y)
            v=v+a*base
            m=m+a*adj
        # Midpoints are used to propose multipliers but not to price them.
        def mid(x):
            return .5*x.l+.5*x.h
        w,_=max_weights(self.p,mid(e),mid(de),mid(m),x,window)
        require(w.min()>=0. and np.isfinite(w).all(), "proposed weights")
        mix=I(w)/I(w).sum(-1)[...,None]
        a=.125+.5*mix
        D=I(((a*self.terms).sum(-1)+.5*(mix*self.extra).sum(-1)).h)
        # Bound each cross-criterion support at this pivot. No need for a uniform
        # inequality at inactive heads if each pivot separately passes.
        minimum=min(obj.check(D,True)["minimum"] for obj,r in zip(self.policies,weights) if r)
        defect=.5*(e.max(-1)-(e*mix).sum(-1)).maximum(0.)
        cost=(m*(defect+999.*defect.sq()/D)).sum(-1).sum(-1)
        coeff=-(a*m[...,None]*de)/self.b.scale
        per=(coeff[...,None]*self.jac).sum(2).sum(1)
        g=cat([op.sum(per[:,t]) for t,op in enumerate(self.map)],0).checked()
        delta=self.linear(x,g)
        require(minimum>0. and delta.h>=0. and cost.h>=0.,"tangent")
        upper=(v+cost+delta).checked()
        return dict(value=packed(v),ce=packed(V(v,BASE)),upper=float(upper.h),
                    ce_upper=float(V(upper,BASE).h),charge=float(cost.h),linear=float(delta.h),
                    margin=minimum,window=window,gradient_width=float((g.h-g.l).max()))


class Recursive:
    def __init__(self,r,moving):
        self.r=r
        require(all(np.isin(b.numpy(),[0.,1.]).all() for b in r.l.tree.bits),"binary preference")
        self.l=l=r.l
        self.beta=[I(3+12*b.numpy().astype(int))/20 if moving else I(np.full(k,9))/20
                   for k,b in zip(l.tree.width,l.tree.bits,strict=True)]
        self.brows=stack([b[g] for b,g in zip(self.beta,l.tree.raw)],1)
        self.parent=[I(np.full(l.tree.width[0],9))/20]+[b[m] for b,m in zip(self.beta[:3],l.parent)]
        self.vlo=self.reduce(I(r.y.l))[1]
        self.vhi=self.reduce(I(r.y.h))[1]

    def reduce(self,y):
        l=self.l
        v=[None]*4
        for t in reversed(range(4)):
            g=l.tree.raw[t]
            b=self.beta[t]
            z=U(y[:,t],b[g])
            if t<3:
                z=(z+(3-t)*U(v[t+1][l.tree.raw[t+1]],b[g]))/(4-t)
            v[t]=V(self.r.group[t].mean(z),b)
        return (U(v[0],BASE)*self.r.mass).sum().checked(),v

    def sensitivity(self,y):
        v,vals=self.reduce(y)
        adj=[]
        for t,q in enumerate(vals):
            before=self.r.mass if t==0 else (
                a[self.l.parent[t-1]]*(4-t)*self.l.size[t]/(5-t)/self.l.size[t-1][self.l.parent[t-1]])
            a=before*grad(q,self.parent[t])/grad(q,self.beta[t])
            adj.append((a/((4-t)*self.l.size[t]))[self.l.tree.raw[t]])
        return v,(stack(adj,1)*grad(y,self.brows)).checked()

    def check(self,D,defect=False):
        b=self.brows
        high=I(self.r.y.h)
        low=I(self.r.y.l)
        f=scale(high,b).maximum(scale(low,b))
        one=(I(999)/1000 if defect else I(1.))
        term=grad(high,b)*(b*W.sq()/(2.*f.sq()*f)+one/(D*grad(low,b).sq()))
        require(term.checked().l.min()>0.,"terminal coefficient")
        steps=[]
        for t in reversed(range(4)):
            p=self.parent[t]
            c=self.beta[t]
            denom=I(term.l[:,t]).inv()
            if t<3:
                denom=denom+(3-t)*I(out.l[self.l.tree.raw[t+1]]).inv()
            credit=(4-t)/self.r.group[t].mean(denom)
            lo=self.vlo[t]
            hi=self.vhi[t]
            sa=grad(lo,p)/grad(lo,c)
            sb=grad(hi,p)/grad(hi,c)
            m=sa.minimum(sb)
            upper=sa.maximum(sb)
            near=(C+c*W/(1-c.sq()).sqrt()).maximum(lo).minimum(hi)
            f=scale(near,c)
            large=scale(lo,c).maximum(scale(hi,c))
            # The signed curvature is bounded by the larger of the two extreme ratios.
            k=(c-p)*W.sq()/2.
            k=(k/(f*f.sq())).maximum(k/(large*large.sq()))
            gap=(m*credit-k).checked()
            out=(gap/upper.sq()).checked()
            require(out.l.min()>0.,"uniform condition")
            steps.append(dict(minimum=float(gap.l.min()),output=float(out.l.min()),
                              ratio=float((k.maximum(0.)/(m*credit)).h.max())))
        return dict(stages=steps[::-1],minimum=min(q["minimum"] for q in steps))


def experiment(p,fit,joint):
    r=Fixed(p)
    uniform=[v.check(r.D) for v in r.policies]
    tests={}
    for k,weights,x in (("constant",(1.,0.),fit["controls"]["constant"]["x"]),
                        ("recursive",(0.,1.),fit["controls"]["recursive"]["x"]),
                        ("joint",(.5,.5),joint["x"])):
        d=r.support(np.array(x),weights,1.e-5)
        a=joint["proof"]["value"] if k=="joint" else fit["controls"][k]["proof"]["discounted"]
        require(d["value"][0]-2.e-12<=a<=d["value"][1]+2.e-12,"price reproduction")
        tests[k]=d
    v=I(tests["constant"]["value"][0])+tests["recursive"]["value"][0]
    sep=v/2.-tests["joint"]["upper"]
    change=2.*sep/(1.+BASE)
    return dict(uniform=uniform,tests=tests,separation=float(sep.l),regret=float(change.l))


@torch.no_grad()
def run():
    start=time.monotonic()
    dest=Path("fluid-enclosed.json")
    require(not dest.exists(),"fresh")
    net,panel,_=initialize(False)
    from test_fluid_interval import platform
    platform()
    book=Book(net,panel,Law(panel.tree))
    rows=[]
    fit=read("fluid-training.json")
    mixed=read("fluid-separation.json")
    for q in (fit,mixed):
        check_sources(q)
    for i,(a,b) in enumerate(zip(fit["reports"],mixed["reports"],strict=True)):
        v=experiment(Portfolio(book,i),a,b)
        rows.append(v)
        print(i,v["separation"],v["tests"]["joint"]["linear"],time.monotonic()-start,flush=True)
    files=("fluid-interval-notes.md","fluid_interval.py","fluid_enclose.py","test_fluid_interval.py",
           "fluid-training.json","fluid-separation.json","fluid_dual.py","fluid_separate.py","fluid.py")
    dump(dest,dict(reports=rows,sources={k:digest(k) for k in files},seconds=time.monotonic()-start))


if __name__=="__main__":
    run()
