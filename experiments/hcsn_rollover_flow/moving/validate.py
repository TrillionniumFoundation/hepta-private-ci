"""Cross-check the finite-maturity stochastic load extension. No fitted data."""
from dataclasses import replace
import json
import numpy as np
from scipy.integrate import quad
from scipy.linalg import solve_banded
from theory.contact import match,debt
from .kernel import Moving,example


def vintages(c,x):
    """First-passage density integrals under the two weighting laws.

    Integrating over maturities first reduces aggregate debt to one integral.
    """
    s,m,p=c.t.sigma,c.t.m,c.t.p
    v=c.b*np.exp(x)
    def leg(a,q,w,recovery):
        def density(t):
            return x*np.exp(-.5*(x+a*s*s*t)**2/(s*s*t))/(s*np.sqrt(2*np.pi*t**3))
        def paid(t):
            return w+(recovery-w)*np.exp(-q*t)
        def surv(t):
            return w+(p-w)*np.exp(-q*t)
        def tail(t):
            return w*(m-t)+(p-w)*(np.exp(-q*t)-np.exp(-q*m))/q
        def expectation(fn):
            return quad(lambda t:density(t)*fn(t),0.,m,epsabs=2.e-11,epsrel=1.e-12)[0]
        return np.array([surv(m)+expectation(lambda t:paid(t)-surv(m)),
                         tail(0.)+expectation(lambda t:(m-t)*paid(t)-tail(t))])
    return leg(c.t.a,c.t.q,c.t.w,c.u/m)+c.kappa*v*leg(c.t.a+1,c.q1,c.w1,0.)


def fd5(f,x,h):
    return (f(x-2*h)-8*f(x-h)+8*f(x+h)-f(x+2*h))/(12*h)


def price_checks():
    errors={k:0. for k in ('reference','density','derivative_V','derivative_L',
                           'derivative_kappa','slope','equity_pde','aggregate_pde',
                           'border','cashflow','scale','bond_pde','mature_vintage','small_x')}
    def add(key,z):
        assert np.isfinite(z).all()
        errors[key]=max(errors[key],np.max(np.abs(z)))
    grids=0
    for p,spread,lam,kappa,dual in [
        (example(),.23,.02,.005,True),(example(),.23,.02,.005,False),
        (example(),.23,.02,.001,True),(example(),.23,.02,.008,True),
        (replace(example(),m=.65,k=.04),.28,.01,.002,False),
        (replace(example(),m=1.2,k=0.),.28,.03,.002,False),
        (replace(example(),m=1.3,k=.02),.35,.03,.003,False),
    ]:
        boot=lambda k:Moving(p,lam,spread,k,dual)
        c=boot(kappa)
        base=boot(0.)
        prior=match(base.t) if dual else base.t
        xx=np.array([-.1,.04,.09,.23,.50,.79])
        V,L=c.b*np.exp(xx)*1.2,1.2
        z,jac=c.values(V,L,gradients=True)
        a=base.values(prior.B*np.exp(xx),1.)
        e,_,_,_,_,_,d,_=prior.raw(xx)
        add('reference',a[:3,1:]-np.array([e,d,debt(prior,xx)[0]])[:,1:])
        add('reference',a[:3,0]-np.array([0.,prior.alpha*prior.B*np.exp(xx[0])/p.m,
                                          prior.alpha*prior.B*np.exp(xx[0])]))
        add('scale',c.values(1.7*V,1.7*L)-1.7*z)
        for i,x in enumerate(xx[1:],start=1):
            add('density',z[1:3,i]-L*vintages(c,x))
        for name,j,estimate in [
            ('V',0,fd5(lambda v:c.values(v,L),V,V*1.e-4)),
            ('L',1,fd5(lambda l:c.values(V,l),L,L*1.e-4)),
            ('kappa',2,fd5(lambda k:boot(k).values(V,L),kappa,2.e-7))]:
            add('derivative_'+name,(estimate-jac[j])/(1+np.abs(jac[j])))
        def border(k):
            z=boot(k)
            return np.array([z.b,z.B,z.u,z.alpha])
        target=np.array([c.db,c.dB,c.du,c.dalpha])
        add('border',(fd5(border,kappa,2.e-7)-target)/(1+abs(target)))
        def edge(h):
            v=c.b*np.exp(h)
            _,d=c.values(v,1.,gradients=True)
            return np.array([d[0,0],d[0,2]-c.alpha] if dual else [d[0,0]])
        h=1.e-4
        add('slope',3*edge(h)-3*edge(2*h)+edge(3*h))
        add('mature_vintage',z[1]-c.bond_age(V,L,p.m))
        xsmall=np.logspace(-11,-7,9)
        actual=np.log((c.b*np.exp(xsmall))/c.b)
        limit=c.checks['equity_stop']/(c.b*c.t.sigma**2)
        a,ja=c.values(c.b*np.exp(xsmall),1.,gradients=True)
        assert min(a[0])>0
        add('small_x',a[0]/(c.b*actual**2*limit)-1)
        # Sixth-order independent two-state stencil in the physical coordinates.
        V=V[1:]
        age=.65*p.m
        def strips(v,l):
            full=c.values(v,l)
            return np.array([full[0],full[2],c.bond_age(v,l,age)])
        step=.003
        h=np.arange(-3,4)[:,None]*step
        s1=np.array([-1.,9,-45,0,45,-9,1])/(60*step)
        s2=np.array([2.,-27,270,-490,270,-27,2])/(180*step**2)
        dx=1+h
        vline,lline=strips(V*dx,L),strips(V,L*dx)
        diff=strips(V*dx,L*dx)-strips(V*dx,L*(1-h))
        grad=lambda f:np.einsum('j,ijk->ik',s1,f)
        hess=lambda f:np.einsum('j,ijk->ik',s2,f)
        mix=hess(diff)/4
        mid=vline[:,3,:]
        Y=L+kappa*V
        m=z[1,1:]
        fE=p.delta*V+m-Y*(p.p+(1-p.tax)*p.C)
        fM=Y*(p.C+p.p)-m
        fd=p.C*Y/p.m-fd5(lambda a:c.bond_age(V,L,a),age,p.m*.0001)
        add('cashflow',fE+fM-(p.delta*V+p.tax*p.C*Y))
        for cosine in [np.full_like(V,-.8),np.sin(8*xx[1:]),np.full_like(V,.8)]:
            vol2=p.sigma**2+spread**2-2*p.sigma*spread*cosine
            cov=p.sigma**2-p.sigma*spread*cosine
            generator=((p.r-p.delta)*grad(vline)+lam*grad(lline)
                       +.5*p.sigma**2*hess(vline)+.5*vol2*hess(lline)+cov*mix)
            r=generator+np.array([fE-p.r*mid[0],fM-p.q*mid[1],fd-p.q*mid[2]])
            add('equity_pde',r[0])
            add('aggregate_pde',r[1])
            add('bond_pde',r[2])
            grids+=len(V)
    return dict(generator_points=grids,errors=errors)


def heat(c,beta,center,disc,x,n):
    """Rannacher startup then Crank-Nicolson in the original pricing measure."""
    domain=3.
    dx,dt=domain/n,c.t.m/(n//3)
    y=np.arange(1,n)*dx
    a=c.t.sigma**2
    drift=c.rho+.5*a-c.p.sigma*c.t.sigma*c.cosine(y,beta,center)
    low=.5*a/dx**2-.5*drift/dx
    high=.5*a/dx**2+.5*drift/dx
    diag=-a/dx**2-disc
    op=np.zeros((3,n-1))
    op[0,1:]=-dt*high[:-1]/2
    op[1]=1-dt*diag/2
    op[2,:-1]=-dt*low[1:]/2
    z=np.zeros(n-1)
    for _ in range(2):
        z[0]+=dt*low[0]/2
        z=solve_banded((1,1),op,z)
    for _ in range(n//3-1):
        rhs=(1+dt*diag/2)*z
        rhs[:-1]+=dt*high[:-1]*z[1:]/2
        rhs[1:]+=dt*low[1:]*z[:-1]/2
        rhs[0]+=dt*low[0]
        z=solve_banded((1,1),op,rhs)
    return z[np.rint(x/dx).astype(int)-1]


def first_passage():
    c=Moving()
    x=np.array([.04,.1,.2,.4,.7])
    rows=[]
    for beta,center,disc in [(.9,.3,0.),(.9,.3,.135),(.5,-.2,0.)]:
        ref=c.original_hit(x,beta,center,disc)
        fd=np.array([fd5(lambda y:c.original_hit(y,beta,center,disc),x,.0001),
                     fd5(lambda b:c.original_hit(x,b,center,disc),beta,.0001),
                     fd5(lambda b:c.original_hit(x,beta,b,disc),center,.0001)])
        grid1=heat(c,beta,center,disc,x,1500)
        grid2=heat(c,beta,center,disc,x,3000)
        row=dict(beta=beta,center=center,discount=disc,hit=ref.tolist(),
                 coarse=np.max(abs(grid1-ref)),fine=np.max(abs(grid2-ref)),
                 extrapolated=np.max(abs((4*grid2-grid1)/3-ref)),
                 derivative=np.max(abs(fd-c.hit_jacobian(x,beta,center,disc))))
        rows.append(row)
    return dict(margins=x.tolist(),load_weighted=c.t.raw(x)[2].tolist(),cases=rows)


def demo():
    out=[]
    for dual in (False,True):
        c=Moving(dual=dual)
        V,L=128.,1.
        z=c.values(V,L)
        # Freeze current Y for future cashflows, using the same alpha
        # and the same reduced r,s but ignoring endogenous revaluation.
        frozen=replace(c.t,alpha=c.alpha)
        Y=L+c.kappa*V
        out.append(dict(dual=dual,b=c.b,B=c.B,alpha=c.alpha,db=c.db,dB=c.dB,dalpha=c.dalpha,
                        V=V,L=L,Y=Y,candidate_boundary=z[-1],equity=z[0],
                        frozen_boundary=frozen.B*Y,
                        frozen_equity=Y*frozen.raw(np.log(V/(Y*frozen.B)))[0],
                        sufficient_signs=c.checks))
    return out


if __name__=="__main__":
    data=dict(contracts=demo(),verification=price_checks(),hitting=first_passage())
    print(json.dumps(data,indent=2,allow_nan=False))
    assert max(data["verification"]["errors"].values())<5.e-6
    for row in data['hitting']['cases']:
        assert row['derivative']<2.e-9 and row['extrapolated']<1.e-8
