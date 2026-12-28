"""Interval comparison for the continuous problem. Independent of any solved grid."""
from math import factorial
from mpmath import iv


def check():
    iv.dps = 42
    I = iv.mpf
    A,mu,Qlo,Qhi,h,m,q,b,p,C,C2,gl = map(I,
        ('.045','-.005','.095','.10','.03','2','.73','.30','.5','.14','.45','.6'))
    B0,B1 = I('.45'),I('1.6')
    s = iv.sqrt(2*A*m)
    a = mu/(2*A)
    def cdf(x):
        n = 33
        poly = sum((-1)**j*x**(2*j+1)/(2**j*factorial(j)*(2*j+1)) for j in range(n))
        err = abs(x)**(2*n+1)/(2**n*factorial(n)*(2*n+1))
        return I('.5')+(poly+I([-1,1])*err)/iv.sqrt(2*iv.pi)
    def moment(v,eta):
        z = iv.sqrt(a*a+v/A)
        mass = I(0)
        for w in (z,-z):
            t = eta+a+w
            assert abs(t)>I('.01')
            mass += (cdf(w*s)-iv.exp((s*t)**2/2-t*w*s*s)*cdf((w-t)*s))/t
        return eta*mass
    k0,k1 = (a+iv.sqrt(a*a+(Q-h)/A) for Q in (Qlo,Qhi))
    e0,e1 = k0-2*a,k1-2*a
    def bounds(Q,eta,factor):
        H = moment(Q,eta)
        D = iv.exp(-Q*m)*(1-moment(0,eta))
        W = (1-H-D)/(Q*m)
        return H*factor,D*factor,W*factor
    Hl,Dl,Wl = bounds(Qhi,e1,e0/e1)
    Hu,Du,Wu = bounds(Qlo,e0,e1/e0)
    al,au = A*(1+k0)*e0,A*(1+k1)*e1
    L = (1-iv.exp(-Qlo*m))/(Qlo*m)
    Dmax = p+(C/m-p*Qlo+gl*I('.5')/m)*m*L
    def psi(u):
        return u/(1+2*u)
    def linear(B,a1,H,D,W):
        return B*(a1+b*H)+p*(D-1)+C*(W-q)
    high_add = Wu*psi(Dmax)-q*psi(b*B0)
    low_add = Wl*psi(b*B1)-q*psi(Dmax)
    assert high_add>0 and low_add<0
    upper = linear(B0,au,Hu,Du,Wu)+gl*high_add
    lower = linear(B1,al,Hl,Dl,Wl)+gl*low_add
    slope = al+(1-q*gl)*b*Hl
    assert al+b*(Hl+Dl-1)>0
    gap = B0*(al+b*(Hl+Dl-1))+C2*(Wl-q)
    assert upper < 0 and lower > 0 and gap > 0 and slope > 0
    assert gl*L<1 and p>b*B1 and C/m>Qhi*b*B1 and C2>C
    assert C2-C-gl*I('.5')>0 and L>q
    return {k:str(x) for k,x in dict(eta_low=e0,eta_high=e1,a_low=al,a_high=au,
       H_low=Hl,H_high=Hu,D_low=Dl,D_high=Du,W_low=Wl,W_high=Wu,contraction=gl*L,
       debt_ceiling=Dmax,J_at_low_upper=upper,J_at_high_lower=lower,J_B_lower=slope,
       weighted_p2_recovery_gap_lower=gap,tail_coupon_mass=L).items()}


if __name__=='__main__':
    for k,v in check().items():
        print(k,v)
