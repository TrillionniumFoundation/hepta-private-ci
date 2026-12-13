"""Upper envelope under coupled monotone continuation and sharp TV transport."""
import os
for v in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[v]='1'
from fractions import Fraction as F
from pathlib import Path
import itertools as it, json, csv, hashlib
import numpy as np
from scipy.optimize import linprog
P=Path(__file__).resolve().parent
OUT=Path(os.environ.get('OUT',P/'results')); OUT.mkdir(exist_ok=True)
FILE=Path(os.environ.get('PANEL',P.parents[1]/'evidence/sample.npz'))
assert hashlib.sha256(FILE.read_bytes()).hexdigest()=='d48d8d4ebb8eb3ef9a4af42a21b100d02a4b030c57580d836215d797ecea935a'
T=np.load(FILE)
m=T['M'];ga=15/16
theta=np.r_[T['alpha'],T['beta']]
assert abs(sum(theta)-1)<1e-14 and np.array_equal(m,[-13,-6,-2,0,2,6,13])
def save(name,rows):
 with (OUT/name).open('w',newline='')as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def envelope(cost):
 h=np.clip(np.array([1.,-1.])[:,None]*m-cost,-4,4)
 return np.c_[h.max(1),h]
def radial(c):
 H=envelope(c)
 # Delete from components j and move the entire mass to alpha.
 # delta_j <= theta_j, min sum(delta) subject to A delta >= deficit.
 gains=H[:,[0]]-H[:,1:]
 deficit=-H@theta
 res=linprog(np.ones(7),A_ub=-gains,b_ub=-deficit,bounds=np.c_[np.zeros(7),theta[1:]],method='highs')
 assert res.success
 b=-res.ineqlin.marginals
 lo=deficit@b-theta[1:]@np.maximum(gains.T@b-1,0)
 th=theta+np.r_[sum(res.x),-res.x]
 assert min(th)>-1.e-10 and np.min(H@th)>-1e-9 and abs(lo-res.fun)<1e-9
 return res.fun,b,th
def closed(c):
 assert 0.1<=c<=.66
 H=envelope(c);C,P=-H@theta
 x=max(P,0)/(2+c)
 y=(C-(6+c)*x)/8
 assert x>=0 and y>=0 and x<theta[3] and y<theta[1]+theta[2]
 z=theta.copy();z[[0,2,3]]+=[x+y,-y,-x]
 assert min(z)>=0 and min(H@z)>-1.e-12
 l=max(0,(2-c)/(2+c)) if P>0 else 0
 g=H[:,[0]]-H[:,1:]
 assert max(np.array([1,l])@g)<=8+1e-10
 assert abs(x+y-(C+l*P)/8)<1e-12
 return x+y
def zones(data,k):
 s='A' if k in ['N','D']else k
 t=data[s+'_t'];ix=data[s+'_ix'];days=t//86400000
 keep=days<20788 if k=='N' else days>=20788 if k=='D' else np.ones(len(t),bool)
 assert np.all(keep.reshape(-1,4)==keep[::4,None])
 sub=keep[ix]
 return dict(t=t[keep],ix=(keep.cumsum()-1)[ix[sub]],**{u:data[s+'_'+u][sub]for u in ['cost','z']},pay=data[s+'_pay'][keep])
def run():
 H=envelope(.1);a=H@theta
 q=[F(float(x))for x in theta]
 def cap(c):
  y=[min(4,max(-4,F(int(x))-c)) for x in m]
  return q[0]*max(y)+sum(u*v for u,v in zip(q[1:],y))
 bound=cap(F(1,10));tau=cap(0)/sum(q[3:6])
 assert bound<0 and cap(tau)==0 and abs(float(bound)-a[0])<2e-15
 data=dict(theta=theta.tolist(),nominal=a.tolist(),nominal_exact=str(bound),mass_residual=str(sum(q)-1),zero_cost=float(cap(0)),fee_threshold=float(tau),fee_threshold_exact=str(tau),decision_fee=.1)
 # Couplings where the discount-weighted opportunity gap may depend on outcome.
 rng=np.random.default_rng(222)
 ab=rng.uniform(-3.75,3.75,(20000,2,7));z=rng.uniform(-30,30,(20000,7))
 u,v=ab.transpose(1,0,2)
 excess=(np.clip(z+u,-4,4)-v)-np.clip(z,-4,4)-np.maximum(u-v,0)-np.maximum(-v,0)
 assert excess.max()<=4e-15
 data['coupled_tests']=excess.size
 res=[]
 for k in 'TNDYWXZ':
  x=zones(T,k);c=x['cost']+.1
  hc=np.array([envelope(f)@theta for f in c])
  ct=sorted(set([min(c),np.median(c),np.quantile(c,.90),max(c)]))
  for f in ct:
   r,b,t=radial(f)
   if f<=.66:assert abs(r-closed(f))<1e-9
   res.append(dict(group=k,n=len(c),cost=f,call=(envelope(f)@theta)[0],put=(envelope(f)@theta)[1],min_tv=r,dual_call=b[0],dual_put=b[1],move_to_alpha=t[0]-theta[0],put_possible=int((hc[:,1]>0).sum())))
 for c in np.r_[np.linspace(.1,.66,101),.496]:
  assert abs(closed(c)-radial(c)[0])<1e-10
 data.update(tv0=closed(.1),tv_both_at_066=closed(.66))
 save('common_tv.csv',res);(OUT/'coupled.json').write_text(json.dumps(data,indent=2)+'\n')
 print(data)
if __name__=='__main__':run()
