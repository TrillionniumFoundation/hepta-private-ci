"""Exact conditional moments under three hypothetical exchange laws."""
from math import lcm
from ..direct_repeated.study import check
from ..direct_cancel_shift8.rows import counts


LAWS = ("iid","pooled","stratified")
SCALE = 10**12


def prior(c,cap):
    n = sum(c)+3
    return tuple(v+1 for v in c),n,min(n,cap or n)


def dot(x,y):
    return sum(a*b for a,b in zip(x,y,strict=True))


class Distribution:
    def __init__(self,rows,law):
        check(law in LAWS and rows,"law")
        for row in rows:
            counts(row)
        self.size = len(rows)
        self.law = law
        self.original = list(map(sum,rows))
        if law!="stratified":
            rows = [list(map(sum,zip(*rows,strict=True)))]
        self.n = list(map(sum,rows))
        self.scale = k = lcm(*(max(n,1)**2*max(n-1,1) for n in self.n))
        self.mean = [tuple(x*k//max(1,n) for x in row) for row,n in zip(rows,self.n,strict=True)]
        self.var = [k-dot(x,x)//k if n else 0 for x,n in zip(self.mean,self.n,strict=True)]
        self.cov = [v//max(1,n-1) for v,n in zip(self.var,self.n,strict=True)]

    def exposure(self,c,l):
        check(0<=c<self.size and len(l)==self.size,"owner")
        check(all(0<=a<=b for a,b in zip(l,self.original,strict=True)) and l[c]<self.original[c],
              "unseen target")
        count = sum(l)
        if self.law!="stratified":
            c,l = 0,(count,)
        average = tuple(sum(v*x for v,x in zip(l,col,strict=True))
                        for col in zip(*self.mean,strict=True))
        if self.law=="iid":
            var,extra = count*self.var[c],0
        else:
            var = sum(v*(n-v)*u for v,n,u in zip(l,self.n,self.cov,strict=True))
            extra = 2*l[c]*self.cov[c]
        return self.scale,self.mean[c],self.var[c],average,var,extra,count


def risk(prepared,exposure):
    """Numerator and denominator, with a common integer scale for moments."""
    h,n,a = prepared
    k,q,v,u,variance,extra,l = exposure
    total = a+l
    offset = tuple(a*k*x+n*(y-total*z) for x,y,z in zip(h,u,q,strict=True))
    num = dot(offset,offset)+(v*total**2+variance+extra*total)*k*n*n
    den = (n*k*total)**2
    check(0<=num<=2*den,"Brier range")
    return num,den


def floor(prepared,exposure):
    num,den = risk(prepared,exposure)
    return (num*SCALE)//den


def shift(a,b,t,d,v):
    """R(a,t) - R(b,t), where the law supplies effective d and v."""
    return t*(b-a)*((a+b+2*t)*v-(2*a*b+t*(a+b))*d),((a+t)*(b+t))**2


def synchronization(a,t,u,d,v):
    """R(a,t) - R(a,u). Positive means remote visibility benefits this forecast."""
    return (u-t)*(a*a*(2*a+t+u)*d+(t*u-a*a)*v),((a+t)*(a+u))**2
