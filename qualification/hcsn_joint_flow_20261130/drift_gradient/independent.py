import numpy as np, json
from pathlib import Path
from scipy.special import roots_legendre, ndtr, log_ndtr

r=Path(__file__).resolve().parent
law=json.loads((r/'results.json').read_text())
d,s,t1,t=.42,.45,.32,.85; t2=t-t1
nodes,wt=roots_legendre(144);nodes=(nodes+1)*(d+4)/2-4;wt=wt*(d+4)/2
y=nodes[:,None];z=nodes[None,:]
def density(start,end,b,time):
    width=s*np.sqrt(time)
    pdf=np.exp(-.5*((end-start-b*time)/width)**2)/(width*np.sqrt(2*np.pi))
    return pdf*(-np.expm1(-2*(d-start)*(d-end)/width**2))
def by_joint(e,eta):
    b1=.22;b2=.22+s*e*np.tanh(4*y)
    a=density(0.,y,b1,t1);b=density(y,z,b2,t2)
    weights=a*b*wt[:,None]*wt[None,:]
    score=.36*(y-b1*t1)/s**2+(.36+s*eta*np.cos(3*y))*(z-y-b2*t2)/s**2
    return 1-weights.sum(),-np.sum(weights*score)
recheck=[]
for row in law['quadrature_rows']:
 v,g=by_joint(row['epsilon'],row['eta'])
 recheck.append([abs(v-row['hit']), abs(g-row['true_derivative'])])
def F(d,t,b):
 if t<=0:return 0.
 return ndtr((b*t-d)/np.sqrt(t))+np.exp(2*b*d+log_ndtr(-(b*t+d)/np.sqrt(t)))
# q on the active clock oscillates, so the exact variance budget is known;
# negative drift per variance. Reflection arguments require no monotone path increments.
D=np.cumsum([.13,.21,.07]);rho=.09;lo=[];hi=[]
for n,level in enumerate(D):
 budget=.71-n*rho
 exact_variance=.13*budget+.035*np.sin(2*np.pi*budget)/(2*np.pi)
 truth=F(level,exact_variance,-1.4)
 lo.append(truth-F(level,.095*budget,-1.6))
 hi.append(F(level,.165*budget,-1.2)-truth)
assert np.min([lo,hi])>=0 and np.max(recheck)<1e-9
print(json.dumps(dict(independent_killed_two_leg_max_abs=np.max(recheck,axis=0).tolist(),negative_envelope_min_interior_slack=float(np.min([lo,hi]))),indent=2))
