"""Independent small-tree comparisons, curvature, gradients and nontrivial settlement."""
from itertools import product
from types import SimpleNamespace
from fluid import (torch, np, Portfolio, Law, BASE, require, utility, inverse, solve, DEN, link)
from fluid_curve import tighten, transition
from fluid_uniform import uniform


def miniature(seed):
    rng = np.random.default_rng(seed)
    raw = [np.repeat(np.arange(k),16//k) for k in (1,2,2,4)]
    tree = SimpleNamespace(raw=raw,first=np.arange(0,16,4),width=[1,2,2,4],
                           bits=[torch.tensor(np.arange(k)%2) for k in (1,2,2,4)])
    l = Law(tree)
    baseline = np.tile(np.array([[9]*4,[8]*4,[12]*4,[10]*4]),(4,1,1))
    d = np.tile(np.array([[-6,6,0,0],[-10,0,10,0],[-2,0,0,2],[0]*4]),(4,1,1))
    other = baseline+d
    other[:,1:] -= d[:,:-1]
    b = SimpleNamespace(select=lambda i:None,off=baseline[None],on=other[None],
        law=l,cost=np.tile(np.arange(4)*.01,(4,1)),ord=np.array([64.]*4),
        base=rng.uniform(.2,.4,(16,4)),tilt=np.tri(4)*rng.uniform(-.06,.06,(16,4,4)),
        init=np.array([.5]*3),delta=rng.uniform(-.25,.25,(4,4,3)),
        y=rng.uniform(.1,.9,(16,3)),scale=np.array([1.8,.12,.18,.2]))
    return Portfolio(b,0)


def direct(p,x,flag):
    z = p.state(p.real(x))
    errors = z*z
    errors[:,:,0] = -np.log(z[:,:,0])
    e = errors/p.book.scale
    y = 1.-e.sum(-1)/8.-e.max(-1)/2.-p.fee
    return p.l.price(y,flag)


def enumeration():
    rng = np.random.default_rng(115)
    for seed in (1,2,3):
        p = miniature(seed)
        require(p.n==5 and len(p.edges)==2,"coupling")
        for flag in (False,True):
            obj = p.objective(flag)
            feasible = []
            for row in product((0.,.5,1.),repeat=p.n):
                x = np.array(row)
                k,c = p.settle(x)
                require(c.min()>=0 and np.max(k-x*DEN)<=0, "integer fill")
                if (p.real(x)<0.).any():
                    require((k<x*DEN).any(),"intervention")
                    continue
                y = direct(p,x,flag)
                require(abs(inverse(obj.calc(x,0.)[0],BASE)-y)<1.e-12,"replay")
                feasible.append((y,x))
            start,initial = max(feasible,key=lambda v:v[0])
            best,w,_=solve(obj,initial)
            t=tighten(obj,best,1.e-7)
            require(min(t["bound"],w["bound"])+1.e-12>=max(start,direct(p,best,flag)), "incumbent")
            v=uniform(obj)
            for _ in range(12):
                x=rng.uniform(.32,.62,p.n)
                d=rng.uniform(-.25,.25,p.n)
                u,g = obj.calc(x,.001)
                h=2.e-6
                num=(obj.calc(x+h*d,.001)[0]-obj.calc(x-h*d,.001)[0])/(2.*h)
                require(abs(num-g@d)<2.e-9,"derivative")
                for tau in (0.,.01):
                    a=tighten(obj,x,tau)
                    b=obj.proof(x,tau)
                    require(start<=min(a["bound"],b["bound"])+1.e-12,"all witnesses covered")
                if v["passed"]:
                    u,g=obj.calc(x,0.)
                    require(all(utility(y,BASE)<=u+g@(z-x)+1.e-12 for y,z in feasible),
                            "global supergradient")
            print(seed,flag,len(feasible),start,w["value"],w["gap"],t["gap"],v["passed"])


def intervals():
    rng=np.random.default_rng(1981)
    l=rng.uniform(-5.,.6,5000)
    h=l+rng.uniform(.01,2.,len(l))
    z=l+rng.random(len(l))*(h-l)
    a,b=rng.uniform(0.,.9,(2,len(l)))
    r=rng.uniform(.01,3.,len(l))
    for chord in (True,False):
        u,slack=link(z,l,h,a,b,chord)
        for f in np.linspace(0.,1.,33):
            x=l+f*(h-l)
            left=utility(x,a)-utility(z,a)
            right=u*(utility(x,b)-utility(z,b))+slack
            require(max(left-right)<2.e-12,"link support")
    for floor in (0.,.05):
        t,e,_=transition(z,l,h,a,b,r,np.zeros_like(r),floor)
        from fluid import der
        slope=der(z,a)/der(z,b)
        for f in np.linspace(0.,1.,33):
            x=l+f*(h-l)
            dl=utility(x,a)-utility(z,a)
            dr=utility(x,b)-utility(z,b)
            require(max(dl+t*dl**2-slope*(dr+r*dr**2)-e)<2.e-12,"propagated credit")


if __name__=="__main__":
    intervals()
    enumeration()
