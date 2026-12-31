"""Exact integer comparison of two square-root differences. No floating tolerance."""
from collections import Counter
from itertools import product
from math import isqrt
import json
def compositions(n,k):
    if k==1:
        yield (n,)
        return
    for a in range(n+1):
        for rest in compositions(n-a,k-1):yield (a,)+rest
def require(x):
    if not x:raise AssertionError('bound')
def plus(f,u,v):
    """Is f + sqrt(u) <= sqrt(v)?"""
    if f==0:return u<=v
    e=f*f
    if f>0:
        z=v-u-e
        return z>=0 and z*z>=4*e*u
    z=u-v-e
    return z<=0 or z*z<=4*e*v
def at_most(a,b,c,x):
    """sqrt(a)+x <= sqrt(b)+sqrt(c), here a<=5/4 T^2 and b,c>=T^2."""
    if x<=0:return True
    return plus(a+x*x-b-c,4*x*x*a,4*b*c)
def stats(v,p,n,s):
    # scores are -v_i / s
    m=sum(a*b for a,b in zip(p,v))
    a=(n*s)**2+n*sum(a*b*b for a,b in zip(p,v))-m*m
    return -m,a
def check_grid(k,n,s):
    vals=list(product(range(s+1),repeat=k))
    laws=list(compositions(n,k))
    table={p:[stats(v,p,n,s)for v in vals]for p in laws}
    t=n*s
    pairs=Counter()
    separation=[[max(abs(a-b)for a,b in zip(u,v))for v in vals]for u in vals]
    total=joint=extreme=0
    for p in laws:
        for q in laws:
            r=sum(max(0,a-b)for a,b in zip(p,q))
            forms=[]
            for gap in range(s+1):
                linear=gap*n+(s-gap)*r
                c=t*t+(s-gap)**2*r*(n-r)
                forms.append((linear,c,t-linear))
                pairs[gap,r]+=1
            for i,(m,b)in enumerate(table[p]):
                row=separation[i]
                for j,(h,a)in enumerate(table[q]):
                    g=row[j]
                    linear,c,x=forms[g]
                    # beta=0 and beta=1 with M=1 suffice by affinity.
                    require(m-h<=linear and at_most(a,b,c,x+m-h))
                    if m-h==linear and a==c and b==t*t:extreme+=1
                    total+=1
                    joint+=int(g>0 and r>0)
    return [k,n,s,total,joint,extreme]
def check_sharp(n,s):
    T=n*s
    tally=Counter()
    for e in range(s+1):
        for r in range(n+1):
            # On two outputs, common mass 1-r/n. The second is unused by p.
            p=(n,0);q=(n-r,r);w=(e,s);v=(0,s)
            m,b=stats(v,p,n,s);h,a=stats(w,q,n,s)
            linear=e*n+(s-e)*r
            c=T*T+(s-e)**2*r*(n-r)
            require(m-h==linear and a==c and b==T*T)
            require(max(abs(x-y)for x,y in zip(w,v))==e)
            require(at_most(a,b,c,T) and not at_most(a,b,c,T+1))
            # Previous raw bound e/s + (3/2)*r/n. Compare both before the inverse h.
            rhs=2*T+3*r*s-2*r*(s-e)
            require(rhs**2>=4*c)
            tally['strict_unclipped']+=int(rhs**2>4*c)
            # Compare after clipping Phi's raw difference at 1, not the final value.
            old2=min(2*T,2*n*e+3*r*s)
            cap=old2+2*T-2*linear
            require(cap>=0 and cap*cap>=4*c)
            tally['strict_box']+=int(cap*cap>4*c)
            tally['cases']+=1
    return dict(n=n,s=s,**tally)
def samples():
    trials=[]
    # Examples with inverse h(x)=3x/2 and zero fee difference. Report outward Q40 endpoints.
    for e,r,k in [(0,1,2),(1,1,2),(3,1,4),(1,1,8),(0,1,1000),(1,0,3),(0,0,3),(1,1,1)]:
        den=k*k;m=e*k+(k-e)*r
        c=den*den+(k-e)**2*r*(k-r)
        q=1<<40
        u=isqrt(q*q*c)
        lo=(2*(q*(m-den)+u))//(3*den)
        hi=-((-2*(q*(m-den)+u+int(u*u<q*q*c)))//(3*den))
        # w=(e/k,1), v=(0,1) are magnitudes of the negative-valued rewards.
        require(lo<=hi and hi-lo<=2)
        trials.append(dict(e=e,r=r,k=k,sharp_Q40=[lo,hi],prior_fraction=[min(3*k,2*e+3*r),3*k]))
    return trials
def run():
    controls=0
    for a,b,f in product(range(31),range(31),range(-9,10)):
        # Sign checked separately by bracketing roots to 20 decimals and detecting exact ties.
        x=10**20;u=isqrt(a*x*x);v=isqrt(b*x*x)
        exact=(a==b and f==0)or (u*u==a*x*x and v*v==b*x*x and f*x+u==v)
        if not exact:require(abs(f*x+u-v)>1)
        require(plus(f,a,b)==(exact or f*x+u<v));controls+=1
    rows=[check_grid(k,n,4)for k in (1,2,3)for n in range(1,5)]
    return dict(predicate_tests=controls,rows=rows,grid=sum(z[3]for z in rows),
                simultaneous=sum(z[4]for z in rows),witnesses=sum(z[5]for z in rows),
                sharp=[check_sharp(*x)for x in [(64,64),(127,31),(173,59)]],examples=samples())
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=1))
