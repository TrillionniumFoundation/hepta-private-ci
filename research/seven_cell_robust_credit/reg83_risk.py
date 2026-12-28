"""Verify the finite bounds by summation. The continuum fixed-parent limit is integrated separately."""
from fractions import Fraction as F
from math import comb
import sys
from lineage_source import check,wire
from reg83_cpu import solve,nearest

Q=1<<32


def conditional(m,u):
    n=m+2
    base=nearest(Q*(1+u),n)
    d=n+3
    total=[0]*4
    for a in (0,1):
        x,y=u+1+a,m+2-u-a
        weights=[y*(y+1),2*x*y,x*(x+1)]
        fitted=solve(Q,x,y,base)
        fixed=solve(Q,x,y,3*Q//4)
        for j,w in enumerate(weights):
            target=Q*(x+j)
            weight=w*(u+1 if a else m+1-u)
            for i,t in enumerate((base,fitted[j],fixed[j],nearest(target,d))):
                total[i]+=weight*(t*d-target)**2
    keep,learn,freeze,direct=[F(s,Q**2*d**2*n*(n+1)*(n+2)) for s in total]
    mu=F(u+1,n)
    risk=3*mu*(1-mu)/((n+1)*(n+3))+(mu-F(base,Q))**2
    check(keep==risk and direct<=learn<=risk and direct<=freeze)
    check(risk<=F(3,4*(n+1)*(n+3))+F(1,4*Q**2))
    return keep,learn,freeze,direct


def boundary(p):
    # Integrate individual B outcomes under a uniform prior. Real infimum as the mesh vanishes.
    check(F(1,2)<=p<=1)
    def integrate(n,a,b):
        return (b**(n+1)-a**(n+1))/(n+1)
    def term(k,a,b,c):
        # (z-c)^2 times Binomial(2,z) mass for k.
        value=0
        for r in range(3):
            for s in range(3-k):
                coeff=comb(2,k)*comb(2,r)*(-c)**(2-r)*comb(2-k,s)*(-1)**s
                value+=coeff*integrate(k+r+s,a,b)
        return value
    t=1-p
    value=term(2,F(0),p,p)+term(0,p,F(1),p)+term(1,F(0),t,t)+term(1,p,F(1),p)
    check(value==(p**5+t**5)/30+t**4/3-2*t**5/15 and value>=F(1,480))
    return value


def run():
    data={}
    unique=0
    for m in range(121):
        values=[conditional(m,u) for u in range(m+1)]
        unique+=len(values)
        if m in (0,18,30,37,56,60,90,120):
            data[m]=[str(sum(z)/len(z)) for z in zip(*values,strict=True)]
    check(boundary(F(3,4))==F(7,768))
    # The identity uses degree <=5 and is checked at more than five points.
    for i in range(33):
        boundary(F(32+i,64))
    return dict(domain=unique,uniform=data,continuum=str(boundary(F(3,4))))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
