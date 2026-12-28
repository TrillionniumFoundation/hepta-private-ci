"""Outward interval bounds for the fixed parameters, not for computed solutions."""
from math import factorial
from mpmath import iv


def check():
    iv.dps = 42
    I = iv.mpf
    r,delta,sigma,R,h,p,b,q,m,C = map(I,('.08','.04','.3','.11','.07','.65','.30','.73','2','.24'))
    A = sigma**2/2
    a = (r-delta-A)/(sigma**2)
    s = sigma*iv.sqrt(m)
    Q = R+h
    eta = iv.sqrt(a*a+(r+h)/A)-a
    eta1 = iv.sqrt(a*a+r/A)-a
    def cdf(x):
        # Integral of the Taylor polynomial plus the integral remainder enclosure.
        n = 33
        poly = sum((-1)**j*x**(2*j+1)/(2**j*factorial(j)*(2*j+1)) for j in range(n))
        err = abs(x)**(2*n+1)/(2**n*factorial(n)*(2*n+1))
        return I('.5')+(poly+I([-1,1])*err)/iv.sqrt(2*iv.pi)

    def moment(v,rate):
        z = iv.sqrt(a*a+v/A)
        mass = I(0)
        for w in (z,-z):
            t = rate+a+w
            assert abs(t)>I('.01')
            mass += (cdf(w*s)-iv.exp((s*t)**2/2-t*w*s*s)*cdf((w-t)*s))/t
        return rate*mass

    E = iv.exp(-Q*m)
    L = (1-E)/(Q*m)
    T = (1-iv.exp(-(R-r)*m))/((R-r)*m)
    M0,MQ = moment(0,eta),moment(Q,eta)
    W = (1-MQ-E*(1-M0))/(Q*m)
    MR = moment(R,eta1)
    D1 = (I('.5')-I('.05')/R)*iv.exp(-R*m)
    K1 = q*I('.1')+(I('.5')-I('.05')/R)*(1-iv.exp(-R*m))
    B1 = (K1+D1*moment(0,eta1)+I('.05')*MR/R)/(delta*eta1/(eta1-1)+b*MR)
    J0 = I('.15')*(E*(1-M0)-1)+I('.14')*(W-q)
    D = p+(C/m+h*I('.5')-Q*p+I('.6')*I('.5')/m)*m*L
    floor = I('.30')/(1+2*I('.30'))
    ceiling = D/(1+2*D)
    dpsi = 1/(1+2*I('.30'))**2
    lower = J0+I('.6')*(W*floor-q*ceiling)
    upper = J0+I('.6')*(W*ceiling-q*floor)
    slope = delta*eta/(eta-1)+(1-q*I('.6')*dpsi)*b*MQ
    Gmax = ceiling/(1-I('.6')*L/(1+2*D)**2)
    tangent = (W-q)*floor+W*(1-q/T)*(Gmax-floor)
    assert W*floor-q*ceiling < 0 and W*ceiling-q*floor > 0
    assert B1>1 and B1<I('1.01') and D<I('.97')
    assert L*I('.6')<I('.504') and T>q
    assert upper < -I('.06') and lower+(I('2.15')-B1)*slope>I('.01')
    assert slope>I('.17') and tangent < -I('.002')
    return {k:str(v) for k,v in dict(B1=B1,eta=eta,M0=M0,MQ=MQ,W=W,L=L,T=T,
             J0=J0,price_ceiling=D,J_B1_upper=upper,J_B1_lower=lower,
             J_upper_endpoint_lower=lower+(I('2.15')-B1)*slope,
             J_B_lower=slope,G_upper=Gmax,J_gain_upper=tangent).items()}


if __name__=='__main__':
    for k,v in check().items():
        print(k,v)
