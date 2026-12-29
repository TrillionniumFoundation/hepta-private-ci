# Standalone finite-law arithmetic test. No model, source dataset, or caller input.
import itertools,json,hashlib,math
from pathlib import Path
D=12
M=4
S=M*D
laws=[(i,j,D-i-j)for i in range(D+1)for j in range(D-i+1)]
def stats(p,q):
 m=sum(x*y for x,y in zip(p,q))
 v=D*sum(x*y*y for x,y in zip(p,q))-m*m
 return m,v
def require(b):
 if not b:raise ValueError("arithmetic")
out={}
distinct_only={}
for a in list(itertools.combinations(range(M+1),3))+[(0,0,M)]:
 if a==(0,0,M):distinct_only={n:list(r)for n,r in out.items()}
 data=[(p,*stats(p,a))for p in laws]
 for (p,m,v),(q,n,w)in itertools.product(data,repeat=2):
  t=sum(max(0,x-y)for x,y in zip(p,q))
  d=M*t
  if w>=v:A,B,mA,mB=p,q,m,n
  else:A,B,mA,mB=q,p,n,m
  y=a if mA>=mB else [M-j for j in a]
  x=sum(max(0,b-a0)*(M-y0)for a0,b,y0 in zip(A,B,y))
  gap=abs(m-n)
  dv=abs(w-v)
  require(gap<=x<=d and dv<=x*(S-x))
  cap=min(t,D//2)
  require(dv<=M*M*cap*(D-cap))
  # beta * M = 2. Exact envelope for a linear penalty of maximum admissible slope.
  obj=S*gap+dv
  bound=S*d+d*(S-d)
  require(obj<=bound)
  r=out.setdefault(t,[0,0,0,0,0])
  r[0]+=1
  r[1]=max(r[1],dv)
  r[2]=max(r[2],obj)
  r[3]+=int(dv==M*M*cap*(D-cap))
  r[4]+=int(obj==bound)
for t,r in out.items():
 u=min(t,D//2)
 require(distinct_only[t][1]<=M*M*u*(D-u) and distinct_only[t][2]==M*t*(2*S-M*t))
 p=(D,0,0)
 q=(D-t,t-u,u)
 require(sum(max(a-b,0)for a,b in zip(p,q))==t)
 require(stats(q,(0,0,M))[1]-stats(p,(0,0,M))[1]==M*M*u*(D-u))
 require(r[1]==M*M*u*(D-u) and r[2]==M*t*(2*S-M*t) and min(r[3:])>0)
# For the concave sqrt penalty, evaluate the maximizing formula independently on a fine grid.
peak=0
cases=0
for m,dt,bm in itertools.product([.25,1,4],[.03125,.5,3],[0,.25,1,2,3,8]):
 b=bm/m
 def f(x):return m*x+b*m*m*x*(1-x)/(math.sqrt(1+m*m*x*(1-x)/dt)+1)
 xmax=min(1,(1+math.sqrt((4*dt+m*m)/(bm*bm*dt+m*m)))/2)
 best=0
 for j in range(8193):
  x=j/8192
  best=max(best,f(x))
  closed=f(min(x,xmax))
  require(best<=closed+1e-12 and closed<=m*x*(1+bm/2)+1e-12)
  peak=max(peak,closed-best)
  cases+=1
r=dict(pairs=sum(x[0]for x in out.values()),buckets=out,distinct_only=distinct_only,grid=cases,coarse_gap_lt_1e_5=peak<1e-5,slope_profiles=54)
require(r['pairs']==91091 and r['coarse_gap_lt_1e_5'])
raw=json.dumps(r,sort_keys=True,separators=(',',':')).encode()
Path('modulus330.json').write_bytes(raw)
print('MODULUS330',len(raw),hashlib.sha256(raw).hexdigest(),raw.decode())
