"""Exhaustive simplex sensitivity of two-right PRICE control and calibration interventions.
T and A overlap earlier historical studies. No parameter is fitted from A or W/X/Y/Z outcomes."""
import numpy as np, itertools, hashlib, json, csv
from scipy.special import softmax
from pathlib import Path
P=Path(__file__).resolve().parents[1]
D=P/'evidence';R=P/'results';R.mkdir(exist_ok=True)
z=np.load(D/'sample.npz'); f=np.load(D/'family.npz'); s=np.load(D/'score.npz')
assert hashlib.sha256((D/'sample.npz').read_bytes()).hexdigest()=='d48d8d4ebb8eb3ef9a4af42a21b100d02a4b030c57580d836215d797ecea935a'
ii=f['ix'];i=z['A_ix']
assert np.array_equal(ii-32,i) and np.array_equal(s['ts'][ii],z['A_t'][i]-z['A_age'])
assert np.array_equal(s['day'][ii],z['A_t'][i]//86400000)
assert np.allclose(s['cost'][ii],z['A_cost']+.1,rtol=0,atol=1.e-12)
assert np.allclose(s['pay'][32:],z['A_pay'],equal_nan=True)
ga=15/16;V=z['V']*ga;M=z['M']
alpha=float(z['alpha']); beta=z['beta']; b=beta/(1-alpha)
assert abs(b.sum()-1)<1.e-12 and b.min()>0 and np.all(np.diff(M)>0)
sym=(b+b[::-1])*.5
early=f['score'][113,:177].astype(float)
mu=early.mean(0)
prior=np.bincount(f['y'],minlength=7)+.5;prior/=prior.sum()
temp=4/np.quantile(np.ptp(early-mu,axis=1),.90)
# The last two arms use only the early block for shifts and scaling.
menu={'v8':(alpha,b,'native'),'reflect':(alpha,b[::-1],'native'),'sym':(alpha,sym,'native'),
      'sym10':(.10,sym,'native'),'sym25':(.25,sym,'native'),'raw':(1.,b,'native'),
      'sym10center':(.10,sym,'center'),'sym25center':(.25,sym,'center'),
      'sym25expand':(.25,sym,'expand'),'sym10expand':(.10,sym,'expand'),
      'early_prior':(0.,prior,'native'),'prior_expand':(.25,prior,'expand')}
def dump(name,rows):
 with (R/(name+'.csv')).open('w',newline='')as fp:
  w=csv.DictWriter(fp,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def adv(idx,cost):
 return np.stack([np.clip(sign*M-cost[:,None,None]-.1+V[idx%4,:2,None],-4,4)-V[idx%4,1:,None] for sign in (1,-1)],2)
def best(H,al,b0):
 # Max min{Q_a-Q_wait,Q_a-Q_opposite} on the full simplex.
 means=H@b0;vertex=al*H+(1-al)*means[...,None]
 poly=np.minimum(vertex,vertex-vertex[:,:,::-1])
 upper=poly.max(3)
 assert np.array_equal(upper[:,:,0],poly[:,:,0,-1]) and np.array_equal(upper[:,:,1],poly[:,:,1,0])
 return upper,vertex
def threshold(H,b0):
 # For both sides the extremal point maximizes each margin separately.
 v=H@b0
 end=np.stack([H[:,:,0,-1],H[:,:,1,0]],2)
 opp=np.stack([H[:,:,1,-1],H[:,:,0,0]],2)
 def positive(base,peak):
  assert (peak>=base-1.e-12).all()
  return np.where(peak<=0,np.inf,np.maximum(0,-base/np.maximum(peak-base,1.e-100)))
 return np.maximum(positive(v,end),positive(v-v[:,:,::-1],end-opp))
def path(H,p,idx,n):
 a=(H*p[:,None,None,:]).sum(3)
 lookup=np.zeros((n,2),int)
 lookup[idx]=np.array([0,1,-1])[np.concatenate([np.zeros(a.shape[:2]+(1,)),a],2).argmax(2)]
 act=np.zeros(n,int);left=np.full(n//4,2)
 for j in range(4):
  act[j::4]=np.where(left,lookup[np.arange(j,n,4),left-1],0)
  left-=abs(act[j::4])
 assert left.min()>=0
 return act
def score(act,pay,dates):
 for j,lag in enumerate((1,250,1000)):
  for fee in (0.,.1,.25,.50):
   reward=np.where(act!=0,act*pay[:,j,0]-pay[:,j,1]-fee,0.).reshape(-1,4)
   lo=hi=0.
   for a in reward.T[::-1]:
    lo=np.nan_to_num(np.clip(a+ga*lo,-4,4),nan=-4.)
    hi=np.nan_to_num(np.clip(a+ga*hi,-4,4),nan=4.)
   days=np.unique(dates)
   assert (dates.reshape(-1,4)==dates[::4,None]).all()
   if np.isfinite(reward).all():
    m=(days[:,None]==dates[None,::4])
    daily=np.stack((m@reward.sum(1),m@lo))
    # Retain a strict positive sum after deleting at most two UTC dates.
    del2=daily.sum(1)-np.maximum(np.sort(daily,axis=1)[:,-2:],0.).sum(1)
    resilient=int((del2>1.e-10).all() and len(days)>2)
   else:resilient=0
   yield dict(robust_cash_ndu=resilient,lag=lag,fee=fee,missing=int(np.isnan(reward).sum()),cash_observed=np.nansum(reward),lower=lo.mean(),upper=hi.mean(),positive_complete=int(np.isfinite(reward).all() and lo.mean()>0 and reward.sum()>0))
bounds=[];acts=[];gates=[];limits=[];qual=[]
for panel in ('T','A','Y','W','X','Z'):
 idx=z[panel+'_ix'];cost=z[panel+'_cost'];scores=z[panel+'_z'];pay=z[panel+'_pay'];times=z[panel+'_t'];assert cost.min()>=0
 assert f['t'].max()+316000<times.min()
 H=adv(idx,cost)
 for mode,prob in [('v8',b),('sym',sym)]:
  th=threshold(H,prob);u,_=best(H,alpha,prob)
  assert np.array_equal(u>0,th<alpha)
  for j,side in enumerate(['call','put']):
   a=th[:,:,j];v=u[:,:,j]
   limits.append(dict(panel=panel,law=mode,side=side,n=a.size,reachable=int((v>0).sum()),max_margin=v.max(),alpha_first=a.min(),alpha_median=np.sort(a.ravel())[a.size//2],alpha_all=a.max()))
 for name,(al,b0,style) in menu.items():
  u,verts=best(H,al,b0)
  if name=='v8':
   assert u[:,:,0].max()<0
  p=al*softmax({'native':scores,'center':scores-mu,'expand':temp*(scores-mu)}[style],axis=1)+(1-al)*b0
  act=path(H,p,idx,len(pay))
  for group,keep in ([('N',times//86400000<20788),('D',times//86400000>=20788)] if panel=='A' else [(panel,np.ones(len(times),bool))]):
   assert np.all(np.ptp(keep.astype(int).reshape(-1,4),axis=1)==0)
   q=keep[idx];a=act[keep]
   gates.append(dict(panel=group,arm=name,branches=int(2*q.sum()),potential_call=int((u[q,:,0]>0).sum()),potential_put=int((u[q,:,1]>0).sum()),potential_both=int(np.all(u[q]>0,axis=2).sum()),call=int((a==1).sum()),put=int((a==-1).sum())))
   for rec in score(a,pay[keep],times[keep]//86400000):acts.append(dict(panel=group,arm=name,**rec))
  if panel=='A':
   label=s['y'][ii];ok=label>=0
   qual.append(dict(name=name,loss=-np.log(np.maximum(p[ok,label[ok]],1.e-300)).mean(),hits=(p[ok].argmax(1)==label[ok]).sum()))
# Stronger distribution-free test. With nonnegative decision fee and cost, zero is the best possible.
u=adv(np.arange(4),np.full(4,-.1))
raw=alpha*u[:,:,:, -1]+(1-alpha)*(u@b)
extreme=raw[:,:,0]
global_bound=float(extreme.max())
margin=best(adv(np.arange(4),np.zeros(4)),alpha,b)[0][:,:,0]
upper=best(adv(np.arange(4),np.zeros(4)),alpha,b)[1][:,:,0,-1]
assert np.allclose(margin,upper) and np.max(upper)<0
# The final slot has zero continuation. On the interval [0,.1] only the middle three payoffs move.
slope=float(beta[2:5].sum())
trial=global_bound/slope
test=best(adv(np.arange(4),np.zeros(4)+trial-.1),alpha,b)[1][:,:,0,-1].max()
assert abs(test)<1.e-12 and 0<trial<.1
assert np.array_equal(upper.argmax(),extreme.argmax())
dump('reach_limits',limits);dump('reach_paths',gates);dump('reach_payment',acts);dump('reach_quality',qual)
res=dict(min_decision_fee_exclusion=trial,nominal_max_call=upper.max(),nominal_slots=upper.tolist(),zero_cost_max_call=global_bound,zero_cost_by_slot=extreme.tolist(),alpha=alpha,intercept=beta.tolist(),temp=temp,price_class_candidates=np.where(beta+alpha>=beta.max())[0].tolist(),tested=sum(a['n'] for a in limits if a['law']=='v8' and a['side']=='call'))
print(json.dumps(res))
(R/'reach.json').write_text(json.dumps(res,indent=2))
