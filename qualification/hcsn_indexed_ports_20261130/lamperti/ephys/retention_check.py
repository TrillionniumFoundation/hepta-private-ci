"""Enumerated latent reset sequences, convolution and seeded nonconcave stationary checks."""
import itertools
import json
from pathlib import Path
import numpy as np
from scipy.integrate import quad
from post_spike import hitlog
from gamma_closed_port import logtails
import reset_retention as rt


def main():
    ini=.7;dr=.4;m=-.35;b=.8;k=1.3;rt.PERIOD=3.;rt.REF=.1
    tab=rt.blocks(ini,dr,m,b,k,[.25,.77,1.35,2.31]);a,s=rt.polynomial(tab,tab[0,0]);M=len(tab)
    errors=[]
    for x in (0.,.03,.29,.7,1.):
        total=0.
        for retained in itertools.product([0,1],repeat=M-1):
            breaks=[0]+[j+1 for j,z in enumerate(retained) if not z]+[M]
            logs=sum(tab[l,u-1] for l,u in zip(breaks,breaks[1:]))-tab[0,0]
            z=sum(retained);total+=x**z*(1-x)**(M-1-z)*np.exp(logs)
        errors.append(abs(total-np.exp(s)*rt.evaluate(a,x)))
    assert max(errors)<2e-13
    # With a long refractory no third event fits. Check all possible path mass
    # by independent one-dimensional integration for any retention probability.
    T=1.4;r=.8;rt.PERIOD=T;rt.REF=r
    P0=np.exp(logtails(ini,m,b,k,T)[0]);out={}
    def path(t):
        initial=np.exp(hitlog(ini,m,b,k,t));h=T-t-r
        if h<=0:return initial,0.,0.
        be=b+(ini+m*t)**2/(2*t);start=np.exp(logtails(dr,m,be,k+.5,h)[1]);fresh=np.exp(logtails(dr,m,b,k,h)[1])
        return initial,start,fresh
    for x in (0.,.4,1.):
        def single(t):
            tb=rt.blocks(ini,dr,m,b,k,[t]);B,c=rt.polynomial(tb,tb[0,0]);return np.exp(tb[0,0]+c)*rt.evaluate(B,x)
        def multi(t):
            v,post,prior=path(t);return v*(x*post+(1-x)*prior)
        P1=quad(single,0,T,points=[T-r],epsabs=1e-10,epsrel=2e-9)[0]
        P2=quad(multi,0,T-r,epsabs=1e-10,epsrel=2e-9)[0]
        out[str(x)]=[float(P0),P1,P2,float(P0+P1+P2)]
    assert max(abs(v[3]-1) for v in out.values())<2e-8
    # Positive Bernstein coefficients can yield a nonconvex fitting landscape.
    trial=dict(d=[dict(basis=np.array([.1,2.,.01,.01,.01,2.,.1]),scale=0.)])
    roots=rt.solve(trial)
    assert len(roots['critical'])==3 and roots['nll']<min(roots['endpoints'])
    Path('retention_check.json').write_text(json.dumps(dict(enumeration_errors=errors,
       normalization=out,multiextrema=roots),indent=2)+'\n')


if __name__=='__main__':main()
