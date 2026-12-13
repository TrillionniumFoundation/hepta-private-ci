"""Retrospective B-only physical edit versus matched projected Adam on PRICE."""
import os,hashlib,json,sys
from pathlib import Path
import numpy as np
from scipy.special import softmax
import eval as replay
P=Path(__file__).resolve().parent
D=replay.D
doc=replay.get(D/'new.npz','1bc69f7c57198431b5fece813609f05d97ec54c895f57cf65a3c0481fa678e87')
packet=replay.get(D/'bfit.npz','7b2d37d716171e00ad683526b4c5072e299caffae8601ac1510f4d6b9d1fb8d5')
M,V=replay.M,replay.V
info=json.loads(str(packet['meta']))
assert all(q['within']and q['restored']==q['original']for q in info)
assert all(q['lower']<=q['before']+1e-6 and q['lower']<=q['stored']+1e-6 for q in info[:5])
assert np.array_equal(np.vstack([doc[k+'_z']for k in 'BCF']),packet['parent'])
assert np.array_equal(np.concatenate([doc[k+'_t'][doc[k+'_ix']]-doc[k+'_age']for k in 'BCF']),packet['anchor'])
def design():
 # A single sequence of positions. Only B target labels are transmitted to the solver.
 o=np.load(D/'B.npz');i=doc['B_ix'];y=o['B_outcome'][i,0];j=np.flatnonzero(y>=0)
 return dict(pos=j.tolist(),y=y[j].tolist(),anchor=(doc['B_t'][i]-doc['B_age'])[j].tolist())
def policies():
 b=doc['beta'];a=float(doc['alpha'])
 theta=np.r_[a,b]
 return {'v8':theta,'unscaled':np.eye(8)[0], 'move025':theta+.025*(np.eye(8)[0]-np.eye(8)[2]),
         'sym010':np.r_[.10,.90*(b+b[::-1])/(2*b.sum())], 'sym025':np.r_[.25,.75*(b+b[::-1])/(2*b.sum())]}
def table(k):
 ix=doc[k+'_ix'];t=doc[k+'_t'];c=doc[k+'_cost']+.1
 obs=np.load(D/(k+'.npz'))
 a=np.searchsorted(packet['anchor'],t[ix]-doc[k+'_age'])
 z=np.concatenate([packet['parent'][None],packet['scores']])[:,a].astype(float)
 y=obs[k+'_outcome'][ix,0];pay=obs[k+'_pay'];b=y>=0;cls=y[b]
 flags=softmax(z,axis=-1)
 G=np.stack([np.clip(s*M-c[:,None,None]+V[ix%4,:2,None],-4,4)-V[ix%4,1:,None]for s in (1,-1)],2)
 scores=[];effects=[];full=[]
 for pol,th in policies().items():
  prob=th[0]*flags+th[1:]
  gains=np.einsum('xijk,axk->axij',G,prob)
  acts=np.zeros((len(prob),len(t),2),dtype='i1')
  acts[:,ix]=np.array([0,1,-1])[np.concatenate([np.zeros(gains.shape[:-1]+(1,)),gains],axis=-1).argmax(-1)]
  if pol=='v8':assert not (acts==1).any()
  path=np.zeros_like(acts[:,:,0]);r=np.full((len(acts),len(t)//4),2)
  for j in range(4):
   path[:,j::4]=np.where(r,np.take_along_axis(acts[:,j::4],(r-1)[...,None],axis=2)[:,:,0],0)
   r-=abs(path[:,j::4])
  assert r.min()>=0
  replay.names=['parent']+[v['arm']+'_'+str(i%5)for i,v in enumerate(info)]
  rows=replay.score(t,ix,path,prob,y,pay,k)
  loss=-np.log(prob[:,b][:,np.arange(len(cls)),cls])
  days=t[ix][b]//86400000
  for i,name in enumerate(replay.names):
   v=[q for q in rows if q['arm']==name]
   point=next(q for q in v if q['lag']==250 and q['fee']==.1)
   vals=[loss[i,days==d].mean()for d in np.unique(days)]
   scores.append(dict(panel=k,calibration=pol,arm=name,radius=0 if not i else info[i-1]['R'],
       nll=point['nll'],brier=point['brier'],hits=point['hits'],labels=point['labels'],
       day_nll=np.mean(vals),trades=point['trades'],calls=point['calls'],missing=point['missing'],
       known=point['known_cash'],lower=point['lower'],upper=point['upper'],
       missing_cells=sum(q['missing']>0 for q in v),passed=sum(q['abs_pass']for q in v),
       vs_same_cal=sum(q['vs_parent']for q in v)))
   for q in v:full.append(dict(calibration=pol,**q))
   if i:effects.append((name,pol,np.array(vals)))
  if pol=='unscaled':
   assert all(0 <= q['hits']<=len(cls)for q in rows)
 return scores,effects,full
def summary():
 rows=[];matched=[];details=[]
 for k in 'BCF':
  v,f,h=table(k);rows+=v;details+=h
  for i in range(5):
   for pol in policies():
    d={arm:val for arm,p,val in f if p==pol}
    for arm in ('Adam_mse','Adam_nll'):
     delta=d['closed_'+str(i)]-d[arm+'_'+str(i)]
     matched.append(dict(panel=k,calibration=pol,index=i,contrast='closed-'+arm,
                 day_nll=delta.mean(),days=len(delta),positive=int(sum(delta<0)),drop_one_max=((delta.sum()-delta)/(len(delta)-1)).max()))
 # Validation ranks, comparing the same five radii for every treatment within calibration.
 picks=[]
 for pol in policies():
  for name in ('closed','Adam_mse','Adam_nll'):
   c=min([q for q in rows if q['calibration']==pol and q['panel']=='C' and q['arm'].startswith(name)],key=lambda r:(r['day_nll'],r['radius']))
   o=next(q for q in rows if q['panel']=='F'and q['arm']==c['arm']and q['calibration']==pol)
   picks.append(dict(validation=c['day_nll'],**o))
 replay.save('b_fit_scores.csv',rows);replay.save('b_fit_pairs.csv',matched);replay.save('b_picks.csv',picks)
 replay.save('b_fit_stress.csv',details)
 replay.save('b_fit_solver.csv',[dict(arm=q['arm'],radius=q['R'],written=q['stored_delta'],fit=q['seconds'],sse_pre=q['before'],sse_after=q['stored'],lower=q['lower'],svd_seconds=float(packet['svd_seconds'])if i==0 else 0)for i,q in enumerate(info)])
 for k in 'BCF':
  a=[q for q in rows if q['panel']==k]
  print(k,len(a),sum(q['passed']for q in a),sum(q['passed']==12 for q in a),max(q['passed']for q in a))
 for p in picks:
  if p['calibration']in ['unscaled','v8','sym025']:print(*[p[n]for n in ['calibration','arm','radius','nll','hits','trades','calls','missing','known','passed']])
if __name__=='__main__':
 if '--fit-data' in sys.argv:print(json.dumps(design()))
 else:summary()
