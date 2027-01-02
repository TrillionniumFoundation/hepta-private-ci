"""Distinguish static, randomized, and realized-path feasibility. No lookup of dates in any model."""
import itertools,json,sys
from pathlib import Path
import numpy as np
s=json.load(open(sys.argv[1]))
assert s['total']==4*83 and s['missing']==192 and s['unique']==4
assert sum(v['instances'] for v in s['paths'])==s['total']-s['missing']
v=np.asarray([x['daily']['0.5']for x in s['paths']])
assert v.shape==(4,2,3,16)
active=np.flatnonzero(abs(v).sum((0,1,2)))
assert len(active)==3 and (v[:,:,:,np.setdiff1d(np.arange(16),active)]==0).all()
v=v[:,:,:,active]
a=v[1,:,:,0].min();d=-v[1,:,:,2].min()
b=v[3,:,:,1].min();c=v[2,:,:,2].min()
assert min(a,b,c,d)>0
assert np.all(v[2,:,:,2]==c)
assert not np.any(v[0]) and not np.any(v[1,:,:,1]) and not np.any(v[2,:,:,:2]) and not np.any(v[3,:,:,[0,2]])
z=1/(1/a+1/b+(1+d/a)/c)
w=np.array([0.,z/a,z*(1+d/a)/c,z/b])
dual=np.array([(1+d/c)*z/a,z/b,z/c])
assert abs(dual.sum()-1)<1e-12 and (dual>0).all()
M=np.array([[0,a,0,0],[0,0,0,b],[0,-d,c,0]])
assert np.max(abs(M@w-z))<1.e-12 and abs(w.sum()-1)<1.e-12
assert max(dual@M)<=z+1.e-12
def subsets(n):
 return np.array([np.logical_not(np.isin(np.arange(n),e))for k in range(3)for e in itertools.combinations(range(n),k+1) if len(e)<=2]+[np.ones(n,bool)])
scores={}
for fee in ['0','0.5']:
 m=np.asarray([x['daily'][fee]for x in s['paths']])
 J=m.reshape(4,-1,16)@subsets(16).T
 worst=np.einsum('i,ijk->jk',w,J).min()
 assert worst>=z-1.e-10 and J.min((1,2)).max()<=0
 scores[fee]=float(worst)
s0={k:v for k,v in s.items() if k!='paths'}
s0.update(active_day_count=len(active),paths=[{k:x[k] for k in ('example','instances','calls','puts')}for x in s['paths']],matrix=M.tolist(),expectation=float(z),primal=w.tolist(),dual=dual.tolist(),check=scores,realized_success_probability=0)
Path(sys.argv[2]).write_text(json.dumps(s0,indent=2)+'\n')
print(z,w,dual,scores)
