"""Exact rational all-box, all-step order test for one marked jump row.
Row data are (intensity, conditional mean cost, conditional second raw moment).
The distinguished coordinate 0 is no event and has no event mark.
"""
from fractions import Fraction as F
from itertools import product
def check(condition,why):
    if not condition:raise ValueError(why)

def frac(x):
    check(type(x) in (int,str,F),'exact rational inputs')
    return F(x)

def compile_row(M,beta,delta_max,branches):
    M,beta,h=map(frac,(M,beta,delta_max))
    check(M>0 and beta>=0 and 0<h<=1,'profile')
    qs=[];a=[];z=[]
    for item in branches:
        q,c,s=map(frac,item)
        check(q>=0 and c>=0 and s>=c*c and (c or not s),'mark moments')
        if not q:continue
        qs.append(q);a.append(c);z.append(s)
    total=sum(qs,F(0))
    check(h*total<=1,'Euler mass')
    w=sum((q*(s-c*c) for q,c,s in zip(qs,a,z)),F(0))
    return M,beta,h,(F(0),*qs),(F(0),*a),(F(0),*z),w

def moments(row,v):
    M,beta,h,q,c,s,w=row
    check(len(v)==len(q),'size')
    d=[x-v[0]-a for x,a in zip(v,c)]
    b=sum(u*t for u,t in zip(q,d))
    Gamma=w+sum(u*t*t for u,t in zip(q,d))
    return b,Gamma,d

def test_value(row,v,j,h):
    b,G,d=moments(row,v)
    return 1+G-h*b*b-row[1]**2*max(F(0),d[j]-h*b)**2

def ode(row,j):
    M,beta,h,q,c,s,w=row
    if j==0 or M<=c[j] or beta*beta<=q[j]:return dict(ok=True,case='automatic')
    v=[-M]+[min(F(0),a-M) for a in c[1:]]
    v[j]=F(0)
    p=test_value(row,v,j,F(0))
    expr=1+w+(q[j]-beta**2)*(M-c[j])**2+sum(q[k]*max(F(0),c[k]-M)**2 for k in range(1,len(q)) if k!=j)
    check(p==expr,'ODE extremum')
    return dict(ok=p>=0,case='positive gap',margin=p,witness=v)

def endpoint(row,j):
    M,beta,h,q,c,s,w=row
    if len(q)==1:return dict(ok=True,case='no marks')
    p=[1-h*sum(q)]+[h*qq for qq in q[1:]]
    if p[j]==1:return dict(ok=True,case='one atom')
    knots=sorted({v for k,a in enumerate(c) if k!=j for v in (-M-a,-a)})
    def evaluate(z):
        # Conditional means of Y are x. v is the original state vector.
        v=[F(0) if k==j else min(F(0),max(-M,z+a)) for k,a in enumerate(c)]
        b,G,d=moments(row,v)
        return d[j]-h*b,1+G-h*b*b,v
    trials=[]
    for start,end in zip(knots,knots[1:]):
        a,b=start,end
        da=evaluate(a)[0];db=evaluate(b)[0]
        check(da>=db,'monotone gap')
        if da<=0:continue
        if db<0:b=a+(b-a)*da/(da-db)
        def val(x):
            z=a+x*(b-a)
            d,D,v=evaluate(z)
            check(d>=0,'clipped')
            return D-beta**2*d*d
        fa,fb,fm=val(F(0)),val(F(1)),val(F(1,2))
        A=2*(fa+fb-2*fm)
        B=fb-fa-A
        xs=[F(0),F(1)]
        if A>0 and 0< -B <2*A:xs.append(-B/(2*A))
        for x in xs:
            z=a+x*(b-a)
            d,D,v=evaluate(z)
            residual=D-beta**2*d*d
            check(residual==fa+x*(B+x*A)==test_value(row,v,j,h),'exact quadratic')
            trials.append((residual,z,v,x))
    if not trials:return dict(ok=True,case='no positive gap')
    difference,z,v,x=min(trials)
    return dict(ok=difference>=0,case='clipped competitors',margin=difference,witness=v,
                common=z,interior=0<x<1,candidates=len(trials))

def certify(M,beta,h,branches):
    row=compile_row(M,beta,h,branches)
    checks=[(ode(row,j),endpoint(row,j)) for j in range(len(row[3]))]
    return dict(all_steps=all(v['ok'] for pair in checks for v in pair),
                flow=all(v[0]['ok'] for v in checks),coordinates=checks)

def corners(row):
    M,beta,h,q,c,s,w=row
    return min(test_value(row,v,j,H) for v in product((-M,F(0)),repeat=len(c))
               for j in range(len(c)) for H in (F(0),h))
