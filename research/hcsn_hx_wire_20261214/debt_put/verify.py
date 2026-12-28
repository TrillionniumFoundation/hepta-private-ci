"""Independent hit density, resolvent, paired root and neural BP checks."""
from solution import np,contract,HX,PANELS,pair,replace
from scipy.integrate import quad
import json

def integral(f,a,b):
    return quad(f,a,b,epsabs=2.e-12,epsrel=2.e-12,limit=160)[0]

def discounted(h,x):
    # Price the actual loss on a hit at t, using a density integral.
    mu=h.r-h.delta-h.sigma**2/2
    def fun(t):
        f=x*np.exp(-(x+mu*t)**2/(2*h.sigma**2*t))/(h.sigma*np.sqrt(2*np.pi*t**3))
        return (h.D-h.Q*np.exp(-h.R*t))*f
    return integral(fun,0.,h.m)

def green(h,x):
    k,eta=h.kappa,h._z(h.r)-h.a
    def f(y):
        return h.bond(y)-h.p-(1-h.tax)*h.C
    def inner(y):
        kernel=np.exp(-k*(x-y)) if y<x else np.exp(-eta*(y-x))
        return (kernel-np.exp(-k*x-eta*y))*f(y)/(h.sigma**2*h._z(h.r))
    e=h.B*(np.exp(x)-np.exp(-k*x))+integral(inner,0,x)+integral(inner,x,np.inf)
    # Smooth fit is independently equivalent to this exponentially weighted moment.
    root=h.delta*h.B/(eta-1)+integral(lambda y:np.exp(-eta*y)*f(y),0,np.inf)
    return e,root

def verify(kw):
    h,q=contract(**kw)
    grid=np.linspace(0,3.,8193)
    c,p,cx,px=pair(h,q,grid)
    base=h.cR+h.D
    assert np.all(np.diff(p)<0.) and np.all(np.diff(c)>0.)
    assert min(p)>0 and p[0]==1 and c[0]==0
    assert np.all(cx[1:]>0) and np.all(px[1:]<0)
    assert max(abs(h._taylor[0]),abs(2*q*h.R/((1-q)*h.sigma**2)))<20
    y=np.arange(5)*1.e-4
    coeff=np.array([-25,48,-36,16,-3])/.0012
    dd=np.array([35,-104,114,-56,11])/(12*1.e-8)
    w=np.stack(pair(h,q,y)[:2])
    true=np.array([h._taylor[0]/h.B,-2*q*h.R/((1-q)*h.sigma**2)])
    err=dict(put_from_bond=float(abs(p-(base-h.bond(grid))/(h.D-h.Q)).max()),
             right_dx=float(abs(w@coeff).max()),right_dxx=float(abs(w@dd-true).max()),
             contact_bond=abs(h.bond(0.)-h.alpha*h.B/h.m),
             skew=abs(h.Q-q*h.D))
    for name in ("density","resolvent","root","jacobian"):
        err[name]=0.
    for x in (.01,.05,.13,.32,.56,1.1):
        e,root=green(h,x)
        err["density"]=max(err["density"],abs(discounted(h,x)/(h.D-h.Q)-pair(h,q,x)[1]))
        err["resolvent"]=max(err["resolvent"],abs(e-h.equity(x)))
        err["root"]=max(err["root"],abs(root))
        u=2.e-6
        fd=(np.array(pair(h,q,x+u)[:2])-np.array(pair(h,q,x-u)[:2]))/(2*u)
        err["jacobian"]=max(err["jacobian"],np.max(abs(fd-pair(h,q,x)[2:])))
    assert all(e<dict(right_dxx=5.e-6,right_dx=5.e-10,jacobian=5.e-9).get(k,1.e-10)
               for k,e in err.items()),err
    return dict(alpha=h.alpha,m=h.m,C=h.C,B=h.B,q=q,den=h.D-h.Q,curvature=true.tolist(),
                cashflow_contact=h.delta*h.B-(1-h.tax)*h.C+h.alpha*h.B/h.m-h.p,
                rest=list(map(float,pair(h,q,.32))),errors=err)

def grad(kw):
    from train import make
    rg=np.random.default_rng(42)
    op=make(*contract(**kw),"put")
    z=op.init("hx",3,4,2,rg)
    x=rg.normal(size=(6,12,3))
    dout=rg.normal(size=(6,2))
    _,_,g,stats=op.run("hx",z,x,dout,input_grad=True)
    g["x"]=stats['dX']
    def obj():
        return (op.run("hx",z,x)[0]*dout).sum()
    errors={}
    for k,p in dict(**z,x=x).items():
        e=0.
        for _ in range(4):
            d=rg.normal(size=p.shape)
            d/=np.linalg.norm(d)
            u=2.e-6
            init=p.copy()
            p[:]=init+u*d
            a=obj()
            p[:]=init-u*d
            b=obj()
            p[:]=init
            e=max(e,abs((a-b)/(2*u)-(g[k]*d).sum()))
        errors[k]=e
    assert max(errors.values())<1.e-7
    return errors

if __name__=="__main__":
    old=HX()
    q=old._terms(0.,0.)[1]/old._terms(0.,old.R)[1]
    z=q*np.exp(-old.R*old.m)
    u=old.alpha*replace(old,C=0).B-z
    v=old.alpha*replace(old,C=old.R).B-1
    assert u<0 and v<0
    a={k:dict(verify(w),bp=grad(w)) for k,w in PANELS.items()}
    a["old"]=dict(q=q,implied_C=old.R*u/(u-v),loss_dx=
                   old.D*old._terms(0.,0.)[1]-old.Q*old._terms(0.,old.R)[1])
    print(json.dumps(a,indent=2))
