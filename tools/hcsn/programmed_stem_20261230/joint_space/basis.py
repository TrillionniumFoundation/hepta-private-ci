"""Integrate the killed Gaussian against local quadratic basis functions."""
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D.parent/'joint_renewal'),str(D.parent/'joint_age_split')]
from rational import S,F,PI,root,phi,up,exponential,must,add,sub,mul,unsigned,prob,lru_cache
from flow import Q,VAR,H,R,grid,pack,ZERO
from split import edit

def scale(v,a):return mul(v,unsigned(a))
def total(c):
    z=ZERO
    for a in c:z=add(z,a)
    return z
def mag(t):return max(abs(v) for v in t)
def overlaps(a,b):return max(a[0],b[0])<=min(a[1],b[1])
def ratio(a,b):
    must(a[0]>=0 and b[0]>0,'positive denominator')
    return a[0]*S//b[1],up(a[1]*S,b[0])

@lru_cache(None)
def density(x,w):
    q=x*x/(2*w)
    norm=root(1/(2*w*PI[1]))[0],root(1/(2*w*PI[0]))[1]
    if q>=48:t=0,up(S*3**48,8**48)
    else:
        t=exponential(-q/8)
        for _ in range(3):t=mul(t,t)
    return mul(t,norm)

def moments(m,w,l,r):
    a=prob(sub(phi(r-m,w),phi(l-m,w)))
    left,right=density(l-m,w),density(r-m,w)
    b=add(scale(a,m),scale(sub(left,right),w))
    c=add(scale(a,m*m+w),scale(sub(scale(left,l+m),scale(right,r+m)),w))
    return a,b,c

def bins(d,u,T,z):
    n=len(z)
    w=VAR*T;h=R/n
    g=exponential(-2*u*d/VAR)
    signed=[ZERO]*n
    base=[]
    target=[ZERO]*3
    for i in range(n):
        left=h*i;right=h*(i+1)
        pos=moments(d+u*T,w,left,right)
        neg=moments(-d+u*T,w,left,right)
        p,b,c=[sub(m,mul(g,k)) for m,k in zip(pos,neg,strict=True)]
        p=prob(p)
        b=(max(0,b[0]),b[1]);c=(max(0,c[0]),c[1])
        must(b[0]<=b[1] and c[0]<=c[1],'moments')
        target=[add(t,s) for t,s in zip(target,(p,b,c),strict=True)]
        base.append(p)
        low=max(0,min(i-1,n-3))
        for j in range(low,low+3):
            a,e=[x for x in z[low:low+3] if x!=z[j]]
            basis=scale(add(sub(c,scale(b,a+e)),scale(p,a*e)),1/((z[j]-a)*(z[j]-e)))
            signed[j]=add(signed[j],basis)
    for k,t in enumerate(target):
        must(overlaps(total(scale(v,y**k) for v,y in zip(signed,z,strict=True)),t),'moment identity')
    return signed,base,target

def project(weights,z,mass,budget):
    positive=[(max(0,l),max(0,h)) for l,h in weights]
    negative=total((max(0,-h),max(0,-l)) for l,h in weights)
    factor=ratio(mass,total(positive))
    corrected=[prob(mul(w,factor)) for w in positive]
    deployed=[v[0]*Q//S for v in corrected]
    extra=budget-sum(deployed)
    j=max(range(len(z)),key=lambda i:corrected[i][0])
    deployed[j]+=extra
    must(min(deployed)>=0 and sum(deployed)==budget,'positive apportionment')
    return corrected,deployed,negative,extra

def compile_pair(u,L,old,obj):
    x,_=grid(L)
    n=len(x);N=8*L;T=H/L
    z=[(2*j+1)*R/(2*N) for j in range(N)]
    ids=[x.index(v) for v in z]
    (parent,r,rows,_,er),delta=edit(u,L,'moment',old,obj['transitions'])
    result={t:dict(matrix=[a.copy() for a in parent],ep=0,diffs=[],diag=[]) for t in ['quadratic','center']}
    for i,d in enumerate(x):
        q,b,target=bins(d,u,T,z)
        mass=prob(total(rows[i][:n]))
        must(overlaps(mass,target[0]),'same finite activity')
        for label,weights in [('quadratic',q),('center',b)]:
            rec=result[label]
            m=rec['matrix'][i]
            corrected,placed,neg,extra=project(weights,z,mass,sum(m[:n]))
            ideal=[ZERO]*n
            m[:n]=[0]*n
            for j,p,a in zip(ids,corrected,placed,strict=True):
                m[j]=a
                ideal[j]=p
            must(sum(m)==Q and min(m)>=0 and m[n:]==parent[i][n:],'row identity')
            differences=[mag(sub(t,s)) for t,s in zip(ideal,rows[i][:n],strict=True)]
            rec['diffs'].append(differences)
            full=ideal+list(delta[i][:2])+[ZERO]*(L-2)+[rows[i][-1]]
            eps=sum(mag(sub(t,(a*(S//Q),)*2)) for t,a in zip(full,m,strict=True))
            rec['ep']=max(rec['ep'],eps)
            errors=[]
            for k in (1,2):
                moment=sum(a*y**k for a,y in zip(placed,z,strict=True))/Q
                errors.append(mag(sub(target[k],unsigned(moment))))
            rec['diag'].append(dict(negative=neg,balance=extra,moments=errors))
    return result,r,rows,er,pack(parent,r)
