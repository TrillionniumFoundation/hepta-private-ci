"""Fixed-sample exact-rational inference; no world generation or fitting."""
from fractions import Fraction as F
from math import comb,isqrt,sqrt,nextafter,inf
from derive_support import fixed_hoeffding_positive,ln2_enclosure

def pack_fraction(x):
    if type(x) is not F:raise TypeError("exact Fraction required")
    return [hex(x.numerator),hex(x.denominator)]
def unpack_fraction(x):return F(int(x[0],16),int(x[1],16))
def display_lower(x):return nextafter(float(x),-inf)
def display_upper(x):return min(1.,nextafter(float(x),inf))
def sqrt_upper(x,bits=60):
    if type(x) is not F or x<0:raise ValueError("nonnegative rational")
    n=x.numerator<<(2*bits);d=x.denominator;k=isqrt(n//d)
    if k*k*d<n:k+=1
    return F(k,1<<bits)
def paired_summary(values,span,primary=False):
    if not values or any(type(v) is not F for v in values):raise ValueError("complete exact sample")
    n=len(values);mean=sum(values,F(0))/n
    if any(abs(v)>span for v in values):raise ValueError("proved support violated")
    var=sum(((v-mean)**2 for v in values),F(0))/(n-1) if n>1 else F(0)
    out={"n_worlds":n,"mean":float(mean),"mean_exact":pack_fraction(mean),
         "paired_standard_error_descriptive":sqrt(float(var/n)),"negative_worlds":sum(v<0 for v in values),
         "zero_worlds":sum(v==0 for v in values),"positive_worlds":sum(v>0 for v in values),
         "minimum":float(min(values)),"maximum":float(max(values))}
    if primary:
        if n!=64:raise ValueError("primary requires 64 complete worlds per domain")
        hi=ln2_enclosure()[1];penalty=span*sqrt_upper(F(14,n)*hi)
        out.update(alpha="1/128",support_radius_exact=pack_fraction(span),
            lcb_dyadic_outer_lower=display_lower(mean-penalty),lcb_dyadic_outer_lower_exact=pack_fraction(mean-penalty),
            exact_hoeffding_positive=bool(fixed_hoeffding_positive(mean,span,64,7)),
            predicate="mean>0 and n*mean^2 > 2*R^2*7*ln2_upper; display LCB has an additional outward dyadic sqrt enclosure")
    return out
def cp_upper(k,n,alpha=F(1,20),steps=48):
    if type(k) is not int or type(n) is not int or not 0<=k<=n or n<1:raise ValueError("binomial counts")
    if k==n:return F(1)
    lo=F(0);hi=F(1)
    for _ in range(steps):
        mid=(lo+hi)/2
        cdf=sum((F(comb(n,j))*mid**j*(1-mid)**(n-j) for j in range(k+1)),F(0))
        if cdf>alpha:lo=mid
        else:hi=mid
    return hi

