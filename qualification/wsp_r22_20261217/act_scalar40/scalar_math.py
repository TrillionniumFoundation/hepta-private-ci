"""Frozen scalar logistic CE solvers; no model, autograd or data access."""
from __future__ import annotations
import math
SCALE=0.1
DIRECT_BISECTIONS=78
PGD_UPDATES=80

def checked(offsets,features,labels,radius,initial):
 a=tuple(float(x) for x in offsets);b=tuple(float(x) for x in features);y=tuple(labels)
 if not a or len(a)!=len(b) or len(a)!=len(y):raise ValueError("VECTOR_LENGTH")
 if any(type(v) is not bool for v in y):raise ValueError("BOOLEAN_LABELS")
 if not all(math.isfinite(v) for v in a+b+(float(radius),float(initial))):raise ValueError("FINITE")
 if radius<0:raise ValueError("RADIUS")
 return a,b,y,float(radius),min(float(radius),max(-float(radius),float(initial)))

def sigmoid(x):
 if x>=0:
  z=math.exp(-x);return 1/(1+z)
 z=math.exp(x);return z/(1+z)

def softplus(x):
 return max(0.,x)+math.log1p(math.exp(-abs(x)))

def objective(t,a,b,y):
 return SCALE*math.fsum(softplus(-(ai+t*bi)) if yi else softplus(ai+t*bi)
  for ai,bi,yi in zip(a,b,y))/len(a)

def derivative(t,a,b,y):
 # The label-one branch avoids cancellation in sigmoid(m)-1.
 return SCALE*math.fsum(bi*(-sigmoid(-(ai+t*bi)) if yi else sigmoid(ai+t*bi))
  for ai,bi,yi in zip(a,b,y))/len(a)

def lipschitz(b):
 return (SCALE/4)*math.fsum(bi*bi for bi in b)/len(b)

def projected(t,r):
 return min(r,max(-r,t))

def direct(offsets,features,labels,radius,initial):
 a,b,y,r,t0=checked(offsets,features,labels,radius,initial)
 if r==0 or all(v==0 for v in b):
  return {"t":t0,"branch":"POINT_OR_FLAT","derivative_evaluations":0,
   "bisections":0,"bracket":[t0,t0],"initial":t0}
 lo=-r;hi=r;gl=derivative(lo,a,b,y);gh=derivative(hi,a,b,y)
 if not math.isfinite(gl+gh) or gl>gh:raise ArithmeticError("MONOTONE_FINITE_ENDPOINTS")
 if gl>=0:
  return {"t":lo,"branch":"LEFT_BOUNDARY","derivative_evaluations":2,
   "bisections":0,"bracket":[lo,lo],"initial":t0}
 if gh<=0:
  return {"t":hi,"branch":"RIGHT_BOUNDARY","derivative_evaluations":2,
   "bisections":0,"bracket":[hi,hi],"initial":t0}
 for _ in range(DIRECT_BISECTIONS):
  mid=lo+(hi-lo)/2;g=derivative(mid,a,b,y)
  if not math.isfinite(g):raise ArithmeticError("FINITE_DERIVATIVE")
  if g>0:hi=mid
  else:lo=mid
 return {"t":lo+(hi-lo)/2,"branch":"BRACKETED_ROOT",
  "derivative_evaluations":2+DIRECT_BISECTIONS,"bisections":DIRECT_BISECTIONS,
  "bracket":[lo,hi],"initial":t0}

def projected_gradient(offsets,features,labels,radius,initial):
 a,b,y,r,t=checked(offsets,features,labels,radius,initial);L=lipschitz(b)
 if not math.isfinite(L) or L<0:raise ArithmeticError("LIPSCHITZ")
 if r==0 or L==0:
  return {"t":t,"branch":"POINT_OR_FLAT","derivative_evaluations":0,"updates":0,
   "initial":t,"L":L,"step":None,"objective_initial":objective(t,a,b,y)}
 t0=t
 for _ in range(PGD_UPDATES):
  g=derivative(t,a,b,y);new=t-g/L
  if not math.isfinite(new):raise ArithmeticError("FINITE_GD_UPDATE")
  t=projected(new,r)
 return {"t":t,"branch":"FIXED_80_PROJECTED_GRADIENT",
  "derivative_evaluations":PGD_UPDATES,"updates":PGD_UPDATES,"initial":t0,
  "L":L,"step":1/L,"objective_initial":objective(t0,a,b,y)}

def diagnostics(t,offsets,features,labels,radius):
 # Separate post-fit diagnostic probes, not optimization/selection.
 a,b,y,r,_=checked(offsets,features,labels,radius,t)
 g=derivative(t,a,b,y)
 residual=abs(t-projected(t-g,r))
 return {"objective":objective(t,a,b,y),"derivative":g,
  "projected_stationarity_residual_unit_step":residual,
  "continuous_interval_feasible":abs(t)<=r,
  "derivative_diagnostic_evaluations":1,
  "certified_optimality":False}
