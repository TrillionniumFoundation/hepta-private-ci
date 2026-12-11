"""Interval check for two particular trained real-valued recurrent systems.

Real parameters are exact binary64 constants read from the decoded checkpoint.
Stored bounds printed as floats are for visualization. Gate decisions use
interval endpoints, then exact integer row sums. No matrix spectral solver.
"""
from pathlib import Path
from hashlib import sha256
from types import SimpleNamespace as NS
import json,sys,time,traceback
import numpy as np
import mpmath as mp
from mpmath import iv
from . import network as B, bounded as A
iv.dps=52
I=iv.mpf
n,m=B.G.n,B.G.m
N=n+m+2
dt=I(B.G.dt)
ell,upper=I(B.G.ell),I(B.G.upper)
scale=[I(float(x)) for x in B.SCALE]
base=[[I(float(x)) for x in row] for row in B.BASE]
zero=I(0)
one=I(1)
sites=[(I(i)+.5)/n for i in range(n)]
here=Path(__file__).resolve().parent


def normbound(x):
    return max(abs(i).b for i in x)


def sumprod(a,b):
    return sum((x*y for x,y in zip(a,b)),zero)


def sinh(x):
    return (iv.exp(x)-iv.exp(-x))/2


def cosh(x):
    return (iv.exp(x)+iv.exp(-x))/2


def target(R):
    return 2-4/(iv.exp(R)+1)


def spline(x):
    """Enclose B2 and slope by taking hulls over intersected branches."""
    vals=[]
    grads=[]
    if x.a<=-1.5 or x.b>=1.5:vals.append(zero);grads.append(zero)
    for left,right,t in [(-1.5,-.5,-1),(-.5,.5,0),(.5,1.5,1)]:
        lo=max(left,x.a)
        hi=min(right,x.b)
        if lo>hi:continue
        z=I([lo,hi])
        if t:
            a=1.5-t*z
            vals.append(a**2/2)
            grads.append(-t*a)
        else:
            vals.append(.75-z**2)
            grads.append(-2*z)
    def hull(v):return I([min(a.a for a in v),max(a.b for a in v)])
    return hull(vals),hull(grads)


def setup(row):
    cfg=B.decode(np.array(row['history'][-1]['raw']),channels=row['channels'])
    for name,source in [('params',cfg.p),('relay',cfg.W),('lag',cfg.lag)]:
        if not np.array_equal(row[name],source):raise ValueError(name)
    cells=[]
    for p,W,lag in zip(row['params'],row['relay'],row['lag']):
        D,r,c,L,a,d,tau,beta,*g=map(I,p)
        g[0]-=one
        weights=[spline(I(j+1)-I(lag)/dt)[0] for j in range(4)]
        w=[spline(I(j+1)-d/dt)[0] for j in range(m)]
        tails=[sum(w[j:]) for j in range(m)]
        z=iv.exp(-r*dt)
        chi=(1-z)/dt
        eta=sumprod(w,[z**(j+1) for j in range(m)])
        assert 1.5<d/dt<m-.5 and 1.5<I(lag)/dt<3.5
        assert (a-upper)/(L-upper)>one/n and (L-a)/(L-ell)>one/n
        assert D>0 and r>0 and tau>0 and upper<a<L
        cells.append(NS(D=D,r=r,c=c,L=L,a=a,d=d,tau=tau,beta=beta,g=g,
                        W=list(map(I,W)),weights=weights,w=w,tails=tails,
                        z=z,chi=chi,k=iv.sqrt(chi/D),eta=eta))
    return cells,cfg


def static(p,b,*,full=False):
    Z=p.L-b
    delta=Z/n
    rate=p.D/delta**2
    xa=(p.a-b)/Z
    s=[spline(n*(x-xa)) for x in sites]
    rho=[x[0] for x in s]
    drho=[x[1]*(n*(p.L-p.a)/Z**2) for x in s]
    J=1/(p.d+(Z**2-(p.L-p.a)**2)/(2*p.D))
    dJ=J**2*Z/p.D
    M=[]
    dM=[]
    for i in range(n):
        # min(i,j) = i - (i-j)+. Prefer the smaller sum around reset.
        u=I(.5)+i-sum((i-j)*rho[j] for j in range(i))
        du=-sum(((i-j)*drho[j] for j in range(i)),zero)
        M.append(J/rate*u)
        dM.append((J*du+(dJ-2*J/Z)*u)/rate)
    M.extend(dt*J*x for x in p.tails)
    dM.extend(dt*dJ*x for x in p.tails)
    k,z=p.k,p.z
    a=k*delta/2
    W=2*n*iv.log(a+iv.sqrt(1+a**2))
    dW=-k/iv.sqrt(1+a**2)
    co=cosh(W/2)
    sh=sinh(W/2)
    U=[]
    dU=[]
    for x in sites:
        v=(.5-x)*W
        corr=sinh(v)/(k*co)
        U.append(z/p.chi*(b+Z*x-p.c+corr))
        dU.append(z/p.chi*(1-x+dW*((.5-x)*cosh(v)/(k*co)-.5*corr*sh/co)))
    Ua=sumprod(rho,U)
    dUa=sumprod(rho,dU)+sumprod(drho,U)
    charges=[z**j for j in range(m)]
    U.extend(v*Ua for v in charges)
    dU.extend(v*dUa for v in charges)
    # Convex hull exploits exact partition of unity even across support knots.
    support=[U[i] for i in range(n) if rho[i].b>0]
    convex=I([min(x.a for x in support),max(x.b for x in support)])
    K=(p.eta*convex-U[0])/z
    C=[a-U[0] for a in U]
    dC=[a-dU[0] for a in dU]
    yc=sumprod(M,C)
    dc=sumprod(M,dC)+sumprod(dM,C)
    # For every stationary initial law, E[events at step k] = dt J.
    yn=z*dt*J/(1-z)
    dn=z*dt*dJ/(1-z)
    # Since h/z is at most one and rho is a convex combination,
    # the renewal denominator is at least 1-eta.
    out=NS(y=[b,yc,yn,J],dy=[one,dc,dn,dJ],K=K,den_lb=1-p.eta)
    if not full:return out
    co=cosh(W)
    ho=cosh(W/(2*n))
    fac=sinh(W)/co+sinh(W/(2*n))/ho/(2*n)
    psi=[cosh(W*(1-x))/(co*ho) for x in sites]
    dpsi=[dW*((1-x)*sinh(W*(1-x))/(co*ho)-psi[i]*fac) for i,x in enumerate(sites)]
    pa=sumprod(rho,psi)
    dpa=sumprod(drho,psi)+sumprod(rho,dpsi)
    den=1-p.eta*pa
    dden=-p.eta*dpa
    psi.extend(u*pa for u in charges)
    dpsi.extend(u*dpa for u in charges)
    Ns=[z*v/den for v in psi]
    dNs=[z*(du-v*dden/den)/den for du,v in zip(dpsi,psi)]
    assert 0 in yn-sumprod(M,Ns)
    return NS(**vars(out),M=M,C=C,Ns=Ns,dNs=dNs,dC=dC,Z=Z,
              rho=rho,drho=drho,rate=rate)


def enclose(cells,parts):
    bounds=[[zero,zero],[zero,zero]]
    klb=[]
    for i,p in enumerate(cells):
        for j in range(parts):
            b=ell+(upper-ell)*I([j,j+1])/parts
            s=static(p,b)
            klb.append(s.K.a)
            bounds[i][i]=max(bounds[i][i],abs(sumprod(p.g,s.dy)).b)
            rel=[w*a for w,a in zip(cells[1-i].W,scale)]
            bounds[1-i][i]=max(bounds[1-i][i],abs(sumprod(rel,s.dy)).b)
    rows=[(sum(v)*(upper-ell)/4).b for v in bounds]
    lower=min((1-p.eta).a for p in cells)
    k=min(klb)
    status=bool(max(rows)<1 and lower>0 and k>0)
    return max(rows),dict(parts=parts,row_sums=list(map(float,rows)),K_lower=float(k),
                         denominator_lower=float(lower),passed=status)


def evaluate(cells,q,*,full=False):
    sigma=[1/(1+iv.exp(-x)) for x in q]
    db=[a*(1-a)*(upper-ell) for a in sigma]
    obs=[static(p,ell+(upper-ell)*v,full=full) for p,v in zip(cells,sigma)]
    out=[]
    for i,p in enumerate(cells):
        rel=[(u-v)*a for u,v,a in zip(obs[1-i].y,base[1-i],scale)]
        out.append(target(p.beta+sumprod(p.g,obs[i].y)+sumprod(p.W,rel)))
    return out,obs,db


def box(cells,L,q0):
    q=list(map(I,q0))
    for _ in range(120):
        T=evaluate(cells,q)[0]
        residual=normbound([x-y for x,y in zip(T,q)])
        rad=(residual/(1-L)).b
        if rad<I('1e-34'):break
        q=[x.mid for x in T]
    if not rad<I('1e-18'):raise ArithmeticError('box too wide')
    return [x+I([-rad,rad]) for x in q],rad



def backsolve(X,h):
    """Solve (I-dt*Q)X=rhs at a fixed wall with an interval Thomas sweep."""
    diag=[1+3*h]+[1+2*h]*(n-2)+[1+h]
    for i in range(1,n):
        a=h/diag[i-1]
        diag[i]-=a*h
        X[i]+=X[i-1]*a
    for i in range(n-1,-1,-1):
        assert diag[i]>0
        if i<n-1:X[i]+=X[i+1]*h
        X[i]=X[i]*(1/diag[i])
    return X


def jacobian(cells,q):
    """Interval Jacobian acting on mass-preserving coordinates."""
    T,obs,db=evaluate(cells,q,full=True)
    keep=[j for j in range(A.WIDTH) if j not in [N-3,2*N-3]]
    basis=np.eye(A.WIDTH,dtype=object)[:,keep]
    for i in range(2):
        u=N*i
        basis[u+N-3]=-basis[u:u+N-3].sum(axis=0)
    output=basis.copy()
    for i,p in enumerate(cells):
        s=obs[i]
        k=i*N
        ds=basis[k:k+N]
        h=basis[2*N+16*(1-i):2*N+16*(2-i)].reshape(4,4,-1)
        dq=ds[-2]
        dB=dq*db[i]
        dC=ds[:-2].T@np.array(s.C,dtype=object)+dB*sumprod(s.M,s.dC)
        dN=ds[:-2].T@np.array(s.Ns,dtype=object)+dB*sumprod(s.M,s.dNs)
        dy=[dB,dC,dN,ds[-1]]
        dR=sum(x*w for x,w in zip(dy,p.g))
        for j,w in enumerate(p.weights):
            dR+=sum(x*v for x,v in zip(h[j],p.W))*w
        a=iv.exp(-dt/p.tau)
        dq1=dq*a+dR*((1-a)*(1-T[i]**2/4))
        db1=dq1*db[i]
        X=[]
        for j in range(n):
            X.append(ds[j]+ds[n]*s.rho[j]+(dB+db1)*(s.M[n]*s.drho[j]/2))
        lam=2*s.rate
        dlam=(dB+db1)*(lam/s.Z)
        X[0]-=dlam*(dt*s.M[0])
        for j in range(n-1):
            v=(1-I(j+1)/n)*s.Z/(n*dt*p.D)
            # dPeclet = (db - db_next)(1-face)Z/(n dt D).
            pool=(dB+db1)*((s.M[j]-s.M[j+1])/s.Z)
            diff=(dB-db1)*(v*(s.M[j]+s.M[j+1])/2)
            current=(pool+diff)*(dt*s.rate)
            X[j]-=current
            X[j+1]+=current
        active=backsolve(X,dt*s.rate)
        dJ=active[0]*lam+dlam*s.M[0]
        output[k:k+n]=np.stack(active)
        for j in range(m):
            output[k+n+j]=dJ*(dt*p.w[j])+(ds[n+j+1] if j<m-1 else 0)
        output[k+N-2]=dq1
        output[k+N-1]=dJ
        start=2*N+16*i
        for j in range(4):output[start+j]=dy[j]*scale[j]
        output[start+4:start+16]=basis[start:start+12]
    for i in range(2):
        check=output[N*i:N*i+N-2].sum(axis=0)
        assert all(0 in I(x) for x in check)
    return output[keep],np.array(basis,float),keep


def powers(jac):
    """Represent A^k by M / F with ||A^k-M/F||_inf <= error / F."""
    bits=120
    F=1<<bits
    d=len(jac)
    M=np.empty((d,d),object)
    error=0
    for i in range(d):
        row_error=0
        for j in range(d):
            u=I(jac[i,j])*F
            v=int(u.mid)
            M[i,j]=v
            row_error+=int(abs(u-v).b)+1
        error=max(error,row_error)
    out=[]
    for k in [1,2,4,8,16,32,64,128]:
        size=int(np.max(np.sum(abs(M),axis=1)))
        out.append(dict(power=k,upper=(size+error)/F,integer_size=str(size),integer_error=str(error),
                        passed=bool(size+error<F)))
        if size+error<F:break
        M=(M@M)//F
        # Integer floor quantization contributes at most d ulps per row.
        error=(error*(2*size+error)+F-1)//F+d
    return dict(exponent=bits,trace=out,passed=out[-1]['passed'])


def verify(row):
    cells,cfg=setup(row['trained'])
    trace=[]
    for parts in (16,64,256,1024):
        L,r=enclose(cells,parts)
        trace.append(r)
        if r['passed']:break
    record=dict(channels=row['channels'],stationary_bounds=trace,passed=False)
    if not r['passed']:return record
    center=row['stationary']['solutions'][0]['q']
    q,rad=box(cells,L,center)
    record['box']=[str(a) for a in q]
    record['radius']=float(rad)
    J,basis,keep=jacobian(cells,q)
    vec=A.stationary_vector(cfg,np.array(center))
    ref=A.silent_transition(cfg,vec,linear=True)[1][keep]@basis
    check=np.array([[float(I(x).mid) for x in r] for r in J])
    gap=float(abs(check-ref).max())
    record['double_max_gap']=gap
    record['decay']=powers(J)
    record['passed']=bool(gap<1.e-8 and record['decay']['passed'])
    return record


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def run():
    pin=here/'INTERVAL_MANIFEST.json'
    for f,h in json.loads(pin.read_text())['sources'].items():
        if digest(here.parent/f)!=h:raise ValueError(f)
    prior=json.loads((here/'BOUNDED_RESULT.json').read_text())
    rows=[verify(r) for r in prior['arms']]
    return dict(manifest=digest(pin),mpmath=mp.__version__,iv_dps=iv.dps,
                arms=rows,passed=all(r['passed'] for r in rows))


if __name__=='__main__':
    start=time.perf_counter()
    dst=here/(sys.argv[1] if len(sys.argv)>1 else 'INTERVAL_RESULT.json')
    if dst.parent!=here:raise ValueError('local output only')
    with dst.open('x') as stream:
        try:r=run()
        except Exception:r=dict(passed=False,error=traceback.format_exc())
        r['seconds']=time.perf_counter()-start
        json.dump(r,stream,indent=2,allow_nan=False)
    print(r['passed'],r.get('error'),r['seconds'])
    if not r['passed']:raise SystemExit(1)

