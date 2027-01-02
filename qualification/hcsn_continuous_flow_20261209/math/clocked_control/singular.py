"""80-decimal renewal loss identities at a singular and a regular channel crossing."""
from math import factorial
import mpmath as mp


def test(m):
    mp.mp.dps=80
    x,a,t0=map(mp.mpf,['.3','.72','.8'])
    exp=mp.exp
    root=1-t0*exp(-a)
    def base(j,y):return exp(-y)*mp.fsum(y**k/factorial(k) for k in range(j+1))
    def K(j):return 1.-t0*base(j,a)
    w=mp.mpf('.5')
    def gap(j,b,t):return base(j-1,b)-t*(base(j,a)-exp(-a)*b**j/factorial(j))-K(j)
    def smooth(j,y,b):return base(j,y)-exp(-y)*b**j/factorial(j)
    def evaluate(j,y,b,t):
        return base(j,y)+exp(-y)*(K(j)+t*base(j,a)-base(j,b))/(exp(-b)-t*exp(-a))
    def losses(j,b,s,t):
        ref=evaluate(j,x,s,t)-evaluate(j,x,b,t)
        identity=exp(-x)*(smooth(j,b,b)-smooth(j,s,b))/(exp(-s)-t*exp(-a))
        if ref<=0:raise ArithmeticError('nonpositive regret')
        return ref,abs(ref-identity)/ref
    kappa=(factorial(m)*base(m,a)/root)**(mp.mpf(1)/m)
    constants=[exp(-x)/root*kappa**(m+1)*m/factorial(m+1),
               exp(-x)/root*kappa**2/2]
    powers=[mp.mpf(m+1)/m,mp.mpf(2)/m]
    rows=[]
    for k in [5,10,15,20]:
        for sign in [-1,1]:
            dt=sign*mp.mpf(10)**(-k)
            t=t0+dt
            def solve(j):
                coeff=(factorial(j)*base(j,a)/root)**(mp.mpf(1)/j)
                start=-sign*coeff*abs(dt)**(mp.mpf(1)/j)
                u=mp.findroot(lambda z:gap(j,z*start,t)/dt,(.94,1.06),tol=mp.mpf('1e-55'))
                return start*u
            b1,bm=solve(1),solve(m)
            init=-(base(1,a)+base(m,a))*dt/root
            z=mp.findroot(lambda v:(gap(1,v*init,t)+gap(m,v*init,t))/dt,(.94,1.06),tol=mp.mpf('1e-55'))
            common=z*init
            at1,e1=losses(m,bm,b1,t)
            atm,em=losses(1,b1,bm,t)
            a1,x1=losses(1,b1,common,t)
            am,xm=losses(m,bm,common,t)
            combined=w*(am+a1)
            max_id=max(e1,em,x1,xm)
            ratios=[at1/(constants[0]*abs(dt)**powers[0]),atm/(constants[1]*abs(dt)**powers[1])]
            ratios.append(combined/(w*constants[0]*abs(dt)**powers[0]))
            wall_ratio=abs(bm)/(kappa*abs(dt)**(mp.mpf(1)/m))
            error=max(abs(v-1) for v in ratios+[wall_ratio])
            ok=bool(max_id<mp.mpf('1e-35') and combined<=w*min(at1,atm)
                    and (k!=20 or error<mp.mpf('.01')))
            rows.append(dict(delta=float(dt),regular=float(b1),singular=float(bm),common=float(common),
                  choose_regular_loss_m=float(at1),choose_singular_loss_1=float(atm),
                  equal_weight_best=float(combined),identity_error=float(max_id),ratios=list(map(float,ratios)),
                  wall_ratio=float(wall_ratio),passed=ok))
    static=[]
    for b in [mp.mpf('1e-3'),mp.mpf('1e-6')]:
        val,er=losses(m,mp.mpf(0),b,t0)
        leading=exp(-x)/root*b**(m+1)/factorial(m+1)
        static.append(dict(wall=float(b),regret=float(val),ratio=float(val/leading),error=float(er)))
    return dict(m=m,kappa=float(kappa),coefficients=list(map(float,constants)),
                powers=list(map(float,powers)),samples=rows,exact_anchor=static,
                passed=bool(all(r['passed'] for r in rows) and abs(static[-1]['ratio']-1)<1.e-4))

