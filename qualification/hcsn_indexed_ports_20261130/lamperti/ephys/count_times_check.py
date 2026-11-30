"""Independent ordered-time quadrature of zero, one and two genuine reset events."""
import json
from pathlib import Path
import numpy as np
from scipy.integrate import quad
from scipy.special import betainc,gammaln
from count_times import ordered
from gamma_closed_port import logtails


def integrate(fun,T,r,n,prefix=()):
    if len(prefix)==n:return np.exp(fun(prefix))
    lo=0. if not prefix else prefix[-1]+r
    hi=T-(n-len(prefix)-1)*r
    if lo>=hi:return 0.
    # The final survivor factor changes at T-r; tell Gauss-Kronrod explicitly.
    pt=[T-r] if lo<T-r<hi else []
    return quad(lambda t:integrate(fun,T,r,n,prefix+(t,)),lo,hi,points=pt,
                epsabs=2e-8,epsrel=2e-7,limit=180)[0]


def main():
    T=1.25;r=.17;d=.7;dr=.48;b=.75;k=1.65;m=-.37
    rate=1.4;alpha=2.1;out={}
    for arm in ('persistent_precision','persistent_rate'):
        def density(ts):
            n=len(ts)
            if arm=='persistent_precision':return ordered(d,dr,m,b,k,T,r,ts)
            if not n:A=T
            else:A=ts[-1]-(n-1)*r+max(0.,T-ts[-1]-r)
            return alpha*np.log(alpha)+n*np.log(rate)+gammaln(alpha+n)-gammaln(alpha)-(alpha+n)*np.log(alpha+rate*A)
        def tail(n):
            if n==0:return 1.
            t=T-(n-1)*r
            if arm=='persistent_precision':return np.exp(logtails(d+(n-1)*dr,m,b,k,t)[1])
            return betainc(n,alpha,rate*t/(alpha+rate*t))
        built=[(integrate(density,T,r,n),tail(n)-tail(n+1)) for n in range(3)]
        out[arm]=[dict(n=n,ordered_quadrature=a,independent_count=b,absolute_error=abs(a-b)) for n,(a,b) in enumerate(built)]
        assert max(row['absolute_error'] for row in out[arm])<2e-7
    Path('count_times_check.json').write_text(json.dumps(out,indent=2)+'\n')


if __name__=='__main__':main()
