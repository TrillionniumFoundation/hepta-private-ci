"""Independent killed-resolvent quadrature and obstacle tests for the odd hierarchy."""
import json,math
import numpy as np
from scipy.integrate import quad
from scipy.special import gammaincc
from scipy.optimize import brentq
from pathlib import Path
def case(m):
    # mu=-1/64, D=1/32 and r=3/32, alpha=1.5, eta=2
    r=3/32;D=1/32;a=1.5;b=2.
    def source(x):
        z=x*a
        q=math.fsum(z**i/math.factorial(i) for i in range(m))
        return math.exp(-z)*(r*q+D*a*a*z**(m-1)/math.factorial(m-1))
    def unroll(d):
        factor=1/(D*(a+b))
        # r-resolvent of killed X on the half line, plus terminal value one.
        def integrate(y):
            e=math.exp(a*(y-d)) if y<=d else math.exp(b*(d-y))
            return factor*source(y)*(e-math.exp(-a*d-b*y))
        return math.exp(-a*d)+quad(integrate,0,d,epsabs=1e-14,epsrel=1e-13)[0]+quad(integrate,d,np.inf,epsabs=1e-14,epsrel=1e-13)[0]
    def P(d):return float(gammaincc(m+1,a*d))
    ds=[.001,.034,.09,.146,.21,.8,2.,6.,12.]
    err=max(abs(unroll(x)-P(x)) for x in ds)
    l=np.linspace(-2.,-.1,512)
    slack=min(map(source,l))-r
    assert err<1e-11
    if m%2:assert slack>=-1e-14
    else:assert slack<0
    return dict(m=m,source_left_min_slack=slack,continuation_gap=err,
                risk_range=[P(.146),P(.034)],half=brentq(lambda x:P(x)-.5,0,32),feasible=bool(m%2))
if __name__=='__main__':
    out=dict(controls=[case(m) for m in range(1,10)],half_bound=math.log(2)/1.5)
    print(json.dumps(out,indent=2,allow_nan=False))
