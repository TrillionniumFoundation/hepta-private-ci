"""Outward interval enclosures for the four contact equations, exact decimals."""
from math import factorial
from mpmath import iv


def check():
    iv.dps = 44
    I = iv.mpf
    m,A,mu,q,b,p,Q,gl = map(I,('5','.045','-.005','.73','.16','.20','.11','.12'))
    a = mu/(2*A)
    s = iv.sqrt(2*A*m)

    def cdf(x):
        n = 44
        poly = sum((-1)**j*x**(2*j+1)/(2**j*factorial(j)*(2*j+1)) for j in range(n))
        err = abs(x)**(2*n+1)/(2**n*factorial(n)*(2*n+1))
        return I('.5')+(poly+I([-1,1])*err)/iv.sqrt(2*iv.pi)

    def moment(u,eta):
        z = iv.sqrt(a*a+u/A)
        total = I(0)
        for w in (z,-z):
            t = eta+a+w
            assert abs(t)>I('.01')
            total += (cdf(w*s)-iv.exp((s*t)**2/2-t*w*s*s)*cdf((w-t)*s))/t
        return eta*total

    def slope(u):
        z = iv.sqrt(a*a+u/A)
        return a+z*(2*cdf(z*s)-1)+2*iv.exp(-z*z*s*s/2)/(iv.sqrt(2*iv.pi)*s)
    k0,k1 = (a+iv.sqrt(a*a+rho/A) for rho in (I('.065'),I('.070')))
    e0,e1 = k0-2*a,k1-2*a
    al,au = A*(1+k0)*e0,A*(1+k1)*e1
    def moments(eta,ratio):
        h = moment(Q,eta)
        d = iv.exp(-Q*m)*(1-moment(0,eta))
        return h*ratio,d*ratio,(1-h-d)/(Q*m)*ratio
    Hl,Dl,Wl = moments(e1,e0/e1)
    Hu,Du,Wu = moments(e0,e1/e0)
    Ul,Uu = al+b*Hl,au+b*Hu
    h = slope(Q)
    z = iv.exp(-Q*m)*slope(0)/h
    t = (1-z)/(Q*m)
    zl,zu = Ul*t/b+Wl-q,Uu*t/b+Wu-q
    low = p*(1-Du-z*Uu/b)/zu
    high = p*(1-Dl-z*Ul/b)/zl
    M = p/(1+2*p)
    L = (1-iv.exp(-Q*m))/(Q*m)
    response = q/zl
    cap = high+gl*response*M
    base = low-gl*(response+1)*M
    recovery_gap = z*(Q*m*p-cap)-gl*M
    contraction = gl*(2*L+2*response*(t+L))
    # Right derivative of the unrestricted quote is small compared to beta.
    derivative_gap = z*p-gl*2*M/(s*iv.sqrt(2*iv.pi))
    assert Wu<q and zl>0 and 0<z<1
    assert base>0 and recovery_gap>0 and derivative_gap>0 and contraction<1
    return {k:str(v) for k,v in dict(H_low=Hl,H_high=Hu,D_low=Dl,D_high=Du,
         W_low=Wl,W_high=Wu,z=z,t=t,Zeta_low=zl,Zeta_high=zu,
         C0_low=low,C0_high=high,max_response=response,minimum_base_coupon=base,
         maximum_equivalent_coupon=cap,minimum_Qm_beta_minus_coupon=recovery_gap,
         contraction=contraction,minimum_derivative_gap=derivative_gap).items()}


if __name__=='__main__':
    for k,v in check().items():
        print(k,v)
