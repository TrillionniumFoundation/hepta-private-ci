"""Infimum over v8 upstream perturbations. Hindsight upper on policy capacity only."""
from envelope import *
from scipy import sparse
from scipy.optimize import milp, Bounds, LinearConstraint
from types import SimpleNamespace as NS
def distances():
 q=np.load(os.getenv('DISTANCES',P.parent/'device/cross.npz'));d={}
 for a in ['grid','A']:
  for t,b in zip(q[a+'_ts'],q[a+'_d']):
   if t in d:assert np.array_equal(b,d[t])
   d[t]=b/1e6
 return d
def make(data,k,d):
 x=NS(**zones(data,k))
 name='A'if k in ['N','D']else k
 keep=np.isin(data[name+'_t'][data[name+'_ix']],x.t)
 times=x.t[x.ix]-data[name+'_age'][keep]
 dist=np.array([d.get(t,np.full(6,np.nan))for t in times])
 x.dist=dist;x.n=len(times);x.L=len(x.t)
 assert np.all(x.t.reshape(-1,4)//86400000==x.t[::4,None]//86400000)
 x.days=x.t[::4]//86400000
 return x
def cuts(x,scale='logit'):
 # U(a) is the discounted opportunity value. For fixed v8, Call never wins.
 v=ga*T['V'][x.ix%4]
 h=np.clip(-m-x.cost[:,None,None]-.1+v[:,:-1,None],-4,4)-v[:,1:,None]
 e=h*theta[0]+(h@theta[1:])[...,None]
 z=np.exp(x.z-x.z.max(1,keepdims=True))
 pos=np.maximum(e,0);neg=np.maximum(-e,0)
 assert np.all(np.diff(e,axis=2)<=1e-12)
 count=(pos>0).sum(2);assert np.all(count<7)
 a=(pos*z[:,None]).sum(2);b=(neg*z[:,None]).sum(2)
 log=np.log(b)-np.log(a,where=a>0,out=np.full_like(a,-np.inf))
 denom=np.full_like(a,2.)
 if scale=='row':
  if np.isnan(x.dist).any():raise ValueError("unbound representation")
  denom=np.where(a>0,x.dist[np.arange(x.n)[:,None],np.maximum(0,count-1)],1.)
 q=log/denom
 r=np.full((x.L,3,2),np.inf)
 r[:,:,0]=0
 r[x.ix,1:,0]=np.maximum(-q,0)
 r[x.ix,1:,1]=np.maximum(q,0)
 x.coeff=e;x.zprob=z;x.val=q
 assert np.allclose((z[:,None]*e).sum(2),(a-b),rtol=0,atol=1e-12)
 return r
def paths(x,r):
 # At most two Put events. Each complete policy uses one fixed trajectory per hour.
 opts=[]
 for hh in range(len(x.days)):
  hh0=4*hh
  for s in it.product((0,1),repeat=4):
   if sum(s)>2:continue
   rem=2;rad=0;rew=np.zeros((3,4))
   for j,a in enumerate(s):
    i=hh0+j
    rad=max(rad,r[i,rem,a])
    if a:rew[:,j]=-x.pay[i,:,0]-x.pay[i,:,1]-.5
    rem-=a
   if not np.isfinite(rad)or not np.isfinite(rew).all():continue
   u=0.
   for v in rew.T[::-1]:u=np.clip(v+ga*u,-4,4)
   opts.append((hh,s,rad,np.r_[rew.sum(1),u]))
 return opts
def stress(days):
 y=np.unique(days)
 assert len(y)>=3
 return np.array([~np.isin(days,a)for j in range(3) for a in it.combinations(y,j)])
def problem(x,ops,floors):
 hr,acts,rad,y=map(np.asarray,zip(*ops))
 _,J=np.unique(hr,return_inverse=True)
 n=len(x.days);assert J.max()+1==n
 m=len(hr)
 keep=stress(x.days)
 # Each column is one hour-level trajectory. All lags and deletions share its choice.
 mem=keep[:,hr]
 gains=(y.T[:,None,:]*mem[None,:,:]).reshape(-1,m)
 vals=np.unique(rad)
 def trial(t):
  ok=rad<=t
  if len(np.unique(hr[ok]))<n:return None,'support'
  score=gains[:,ok]
  a=hr[ok];ids=np.where(ok)[0]
  # A cheap exact relaxation. Independent optimal responses to each stress.
  ub=np.zeros((score.shape[0],n))-np.inf
  np.maximum.at(ub,(np.arange(len(ub))[:,None],a),score)
  upper=ub.sum(1)
  if upper.min()<=1e-10:return None,'separable'
  E=sparse.csc_matrix((np.ones(len(a)),(a,np.arange(len(a)))),shape=(n,len(a)))
  res=milp(c=acts[ok].sum(1),integrality=np.ones(len(a)),bounds=Bounds(0,1),constraints=[LinearConstraint(E,1,1),LinearConstraint(sparse.csc_matrix(score),floors,np.inf)],options={'mip_rel_gap':0,'time_limit':25})
  if res.status==2:return None,'integer'
  assert res.success,(res.message,t)
  j=ids[np.flatnonzero(res.x>.5)]
  assert np.array_equal(hr[j],np.arange(n)) and min(gains[:,j].sum(1))>=floors-1e-7
  margin=(gains[:,j].sum(1)).reshape(6,-1).min(1)
  return dict(rad=float(rad[j].max()),trades=int(acts[j].sum()),act=acts[j].ravel().astype('i1'),cash=margin[:3].min(),ndu=margin[3:].min()),'ok'
 a=-1;b=len(vals)
 while b-a>1:
  i=(a+b)//2
  if trial(vals[i])[0]is None:a=i
  else:b=i
 lo,reason=trial(vals[a]) if a>=0 else (None,'base')
 assert lo is None
 prior=vals[a] if a>=0 else 0
 sol=trial(vals[b])[0]if b<len(vals)else None
 return sol,prior,reason,vals[-1]
def verify(x,s):
 # Construct independent per-visit finite logit perturbations with a strict margin.
 scale=s['rad']+1e-7;act=s['act'];idx={t:i for i,t in enumerate(x.ix)}
 rem=0
 for j,a in enumerate(act):
  if j%4==0:rem=2
  if rem>0 and j in idx:
   i=idx[j];e=x.coeff[i,rem-1]
   p=x.zprob[i]*np.exp(np.sign(e)*(1 if a else -1)*scale)
   assert int(p@e>0)==a
  else:assert not a
  rem-=a
 assert np.isfinite(x.pay[act>0]).all()
 y=np.where(act[:,None]>0,-x.pay[:,:,0]-x.pay[:,:,1]-.5,0).reshape(-1,4,3)
 u=0
 for w in y.transpose(1,0,2)[::-1]:u=np.clip(w+ga*u,-4,4)
 assert abs((stress(x.days)@u).min()-s['ndu'])<1e-8
def run(data,keys,d,out):
 rows=[];witness={}
 for k in keys:
  x=make(data,k,d)
  for space in ['logit','row']:
   if space=='row' and np.isnan(x.dist).any():continue
   r=cuts(x,space); ps=paths(x,r)
   support_min=max(min(b[2] for b in ps if b[0]==j) for j in range(x.L//4))
   for target in [1e-5,.1]:
    s,lo,reason,vmax=problem(x,ps,target)
    row=dict(panel=k,space=space,floor=target,states=x.n,support=support_min,threshold=s['rad']if s else 'inf',last_rejected=lo,reason=reason,trades=s['trades']if s else 0,cash=s['cash']if s else None,ndu=s['ndu']if s else None)
    if s is not None and space=='logit':verify(x,s)
    if s is not None:witness[k+'_'+space+str(target)]=s['act']
    rows.append(row); print(k,space,target,row['threshold'],reason,row['trades'],flush=True)
 save(out+'.csv',rows);np.savez_compressed(OUT/(out+'_paths.npz'),**witness)
if __name__=='__main__':run(T,'TNDYWXZ',distances(),'radii')
