"""Certified likelihood-ratio separation between mandatory dates and a norm obstruction.
H is frozen. This analysis grants an arbitrary state-independent bias and a free encoder offset."""
from envelope import *
from math import log
def compress(cost1,cost2):
 # End bins ±6 and ±13 share a payoff at these costs. Merge their calibration mass.
 assert max(cost1,cost2)<2
 p=[F(float(x))for x in theta]
 z=[p[0],p[1]+p[2],p[3],p[4],p[5],p[6]+p[7]]
 a=[F(-4),-2-cost1,-cost1,2-cost1,F(4)]
 b=[F(4),2-cost2,-cost2,-2-cost2,F(-4)]
 return z,a,b
def vertices(d,c1,c2):
 z,a,b=compress(c1,c2)
 assert d<min(z)
 L=[]
 for i,j in it.permutations(range(len(z)),2):
  w=z.copy();w[i]-=d;w[j]+=d
  x,y=[-sum(q*v for q,v in zip(w[1:],h))/(4*w[0])for h in (a,b)]
  assert x+y>0
  L.append((x,y))
 return sorted(set(L))
def envelope_ratio(points):
 # Projective images of the mass transport vertices. Search all pair segments.
 from scipy.spatial import ConvexHull
 A=np.array(points,dtype=float)
 hull=ConvexHull(A)
 best=np.inf
 for i,j in hull.simplices:
  x,y=A[i];p,q=A[j]-A[i]
  roots=np.roots([-p*q*q-q*p*p,-2*p*q*(x+y),p*(1-y*y)+q*(1-x*x)])
  for t in [0.,1.,*[r.real for r in roots if abs(r.imag)<1.e-10 and 0<r.real<1]]:
   a,b=A[i]+t*(A[j]-A[i])
   if a<1 and b<1:best=min(best,(1+a)*(1+b)/((1-a)*(1-b)))
 return best
def lower(pts,b):
 # After clipping to x,y<=1, the two new sides have a nonnegative numerator.
 # The quadratic has indefinite Hessian. Check all original chords exactly.
 for (x,y),(u,v) in it.combinations(pts,2):
  p,q=u-x,v-y
  l,r=F(0),F(1)
  for z,h in [(x,p),(y,q)]:
   if h>0:r=min(r,(1-z)/h)
   if h<0:l=max(l,(1-z)/h)
   if h==0 and z>1:l=F(2)
  if r<l:continue
  A=(1-b)*p*q
  B=(1+b)*(p+q)+(1-b)*(x*q+y*p)
  C=(1+x)*(1+y)-b*(1-x)*(1-y)
  def value(t):return (A*t+B)*t+C
  assert min(value(l),value(r))>=0
  if A>0 and l< -B/(2*A)<r:assert 4*A*C>=B*B
 return True
def run():
 path=Path(os.getenv('PAIR_FILE',P.parent/'device/pairs.json'))
 pairs=json.loads(path.read_bytes());assert len(pairs)==9
 x=zones(T,'D');p=x['pay'][x['ix']]
 valid=np.isfinite(p).all((1,2));z=x['t'][x['ix']]//86400000
 # Necessary decisions at 1 second and fee 0.5 bp after deleting two dates.
 J=[]
 for day,sg in [(20796,1),(20798,-1)]:
  keep=(z==day)&valid
  m=p[:,2,0]*sg;cost=p[:,2,1]+.5
  assert np.max((-m-cost)[keep])<0
  J.append(np.flatnonzero(keep&(m>cost)).tolist())
 assert J==[[1,2,3],[25,26,29]]
 assert {(j['i']-365,j['j']-365)for j in pairs}==set(it.product(*J))
 # Smaller decision costs weaken both constraints, so the minimal pair is sufficient.
 c=[min(F(float(x['cost'][i])) for i in candidates)+F(1,10) for candidates in J]
 rows=[]
 for d in ['0.021304','0.02131','0.0214','0.022','0.023','0.025','0.030','0.035','0.0397']:
  pts=vertices(F(d),*c)
  t=envelope_ratio(pts)
  b=F(int(t*(1-1.e-8)*10**8),10**8)
  assert lower(pts,b)
  target=log(float(b))-1.e-10
  caps=[]
  for pair in pairs:
   span=np.asarray(pair['span']);dist=np.asarray(pair['dist'])/1.e8
   assert np.allclose(span+span.T,0)
   cap=np.min((target-span[dist>0])/dist[dist>0])
   caps.append(cap)
  rows.append(dict(tv=d,odds_lower=str(b),min_span=target,max_base_span=max(np.max(pair['span']) for pair in pairs),min_norm_change=min(caps),row_norm_ratio=min(caps)/.41649,vertices=len(pts)))
 save('pair.csv',rows);print(rows[5])
if __name__=='__main__':run()
