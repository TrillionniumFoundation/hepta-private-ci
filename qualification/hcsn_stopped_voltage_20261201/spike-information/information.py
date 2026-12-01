"""Two simple-hypothesis sample bounds and Fisher information for censored spike observations."""
import json
import math
from itertools import combinations

def phi(x):
    return math.exp(-x*x/2)/math.sqrt(2*math.pi)
def cdf(x):
    return math.erfc(-x/math.sqrt(2))/2
def p_and_gradient(d,a,t):
    root=math.sqrt(t)
    A=(-d-a*t)/root
    C=(-d+a*t)/root
    tail=math.exp(-2*a*d)*cdf(C)
    return cdf(A)+tail,(-2*phi(A)/root-2*a*tail,-2*d*tail)
def categories(d,a,clocks):
    last=0.;last_g=(0.,0.);out=[]
    for t in clocks:
        value,g=p_and_gradient(d,a,t)
        out.append((value-last,(g[0]-last_g[0],g[1]-last_g[1])))
        last=value;last_g=g
    out.append((1-last,(-last_g[0],-last_g[1])))
    if any(q<=0 for q,_ in out):raise ValueError('nonpositive event-probability category')
    return out
def kl(p,q):
    # Discrete quadrature is exact here: event bins and one censor category.
    return math.fsum(a[0]*math.log1p((a[0]-b[0])/b[0]) for a,b in zip(p,q))
def eigenvalues(p):
    x=math.fsum(g[0]**2/q for q,g in p)
    y=math.fsum(g[0]*g[1]/q for q,g in p)
    z=math.fsum(g[1]**2/q for q,g in p)
    high=(x+z+math.hypot(x-z,2*y))/2
    # Cauchy--Binet avoids losing the small eigenvalue for rare-event measurements.
    determinant=math.fsum((g[0]*h[1]-g[1]*h[0])**2/(q*r) for (q,g),(r,h) in combinations(p,2))
    low=determinant/high
    return (low,high)
def lower(d,a,clocks,delta=.05,risk=.05):
    P=categories(d,a,clocks);Q=categories(d+delta,a,clocks)
    D=[kl(P,Q),kl(Q,P)]
    criterion=(1-2*risk)*math.log((1-risk)/risk)
    return dict(clocks=clocks,delta=delta,hit_by_last=1-P[-1][0],kl=D,
                minimum_independent_paths=math.ceil(criterion/min(D)),fisher_eigen=eigenvalues(P))
def calculate():
    diagnostics=[];grad_error=0.
    h=1e-5
    for d in (.25,.75,1.5,3.,4.):
        for t in (.25,1.,4.):
            a=-.25
            p,g=p_and_gradient(d,a,t)
            fd=[(p_and_gradient(d+h,a,t)[0]-p_and_gradient(d-h,a,t)[0])/(2*h),
                (p_and_gradient(d,a+h,t)[0]-p_and_gradient(d,a-h,t)[0])/(2*h)]
            grad_error=max(grad_error,*[abs(x-y) for x,y in zip(g,fd)])
        diagnostics.append(dict(d=d,a=a,quarter_and_one=lower(d,a,[.25,1]),late_only=lower(d,a,[1]),
               quarter_one_four=lower(d,a,[.25,1,4]),close=lower(d,a,[.99,1])))
    assert grad_error<1e-8
    for row in diagnostics:
        assert row['late_only']['minimum_independent_paths']>=row['quarter_and_one']['minimum_independent_paths']>=row['quarter_one_four']['minimum_independent_paths']
    clocks=[.125,.25,.5,1.,2.,4.]
    rows=[]
    for d in (.25,1.5,4.):
        designs=[dict(clocks=c,eigen=eigenvalues(categories(d,-.25,c))) for c in combinations(clocks,2)]
        rows.append(dict(d=d,criterion='max smallest Fisher eigenvalue',best=max(designs,key=lambda x:x['eigen'][0]),all=designs))
    return dict(risk_per_hypothesis=.05,absolute_margin_gap_in_diffusion_units=.05,
        per_trajectory_clocks='jointly observed on one first-passage time; full survival censor category',
        gradients_fd_max_abs=grad_error,rows=diagnostics,clock_design=rows)
if __name__=='__main__':print(json.dumps(calculate(),indent=2,allow_nan=False))
