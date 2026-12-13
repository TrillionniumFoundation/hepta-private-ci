"""Sharp TV infimum over affine calibrators plus unrestricted per-state scores.
All constructed actions are hindsight witnesses. They must never be registered for trading."""
from envelope import *
from scipy.special import softmax
def support(h,z,r):
 # Fractional programming on a box. At an optimum a coordinate equals an endpoint
 # unless its payoff equals the attained expectation.
 w=np.exp(z-z.max())
 ord=np.argsort(-h);a=[]
 for i in range(8):
  f=w*np.exp(-2*r);f[ord[:i]]=w[ord[:i]]
  a.append(h@f/f.sum())
 return max(a)
def bound():
 d=zones(T,'D');i=d['ix'];id9=np.where(d['t'][i]//86400000==20796)[0]
 a=i[id9]
 assert np.array_equal(a,np.arange(4))and np.isfinite(d['pay'][a]).all()
 g=d['pay'][a,2,0];c=d['pay'][a,2,1]+.5
 # No remaining positive Put or Wait cash in this one-day subtest.
 assert max(-g-c)<0
 j=id9[np.flatnonzero((g-c)>0)];cost=d['cost'][j]+.1
 assert i[j[np.argmin(cost)]]==3
 thresholds=[closed(w)for w in cost];tv=min(thresholds)
 h=np.clip(m-min(cost),-4,4)
 assert abs(-envelope(min(cost))[0]@theta/8-tv)<1e-14
 a0=[F(float(v)) for v in theta]
 price=F(float(min(d['cost'][j])))+F(1,10)
 vec=[4]+[max(-4,min(4,F(int(r))-price))for r in m]
 exact=-sum(a*b for a,b in zip(a0,vec))/8
 assert abs(float(exact)-tv)<1.e-14
 rows=[]
 for r in [0,.02,.1,.25,.5,1,2,4,8,16,32]:
  v=[]
  for y,w in zip(j,cost):
   H=np.clip(m-w,-4,4)
   v.append(-(theta[1:]@H+theta[0]*support(H,d['z'][y],r))/8)
  rows.append(dict(radius=r,lower_tv=min(v),argmin=int(i[j[np.argmin(v)]])))
 save('pareto.csv',rows)
 return tv,dict(put_cash_cap_bp=float(max(-g-c)),one_day=len(a),positive_call_slots=i[j].tolist(),cost=cost.tolist(),min_tv=tv,min_tv_exact=str(exact),fixed_logit_min_tv=rows[0]['lower_tv'])
def witness(q,k,x):
 ix=x['ix'];ts=x['t'][ix];u=ga*T['V'][ix%4]
 val=np.stack([np.clip(s*m-x['cost'][:,None,None]-.1+u[:,:2,None],-4,4)-u[:,1:,None]for s in (1,-1)],2)
 # Common neutral raw distribution. At zero cost the same two signed gains vanish.
 e=np.eye(7);h=np.clip(m,-4,4);p=(4-h@q[1:]/q[0])/8
 neutral=(1-p)*e[0]+p*e[-1];assert 0<p<1 and abs(h@(q[1:]+q[0]*neutral))<1e-12
 # An extreme terminal vertex is approached through a strictly positive softmax.
 chosen=np.tile(neutral,(len(ix),1));y=x['pay'][ix]
 actions=np.zeros(len(ix),int);edges=[]
 for d in sorted(set(ts//86400000)):
  pool=[]
  for a,j in [(1,0),(-1,1)]:
   pr=e[6 if a==1 else 0]
   margin=np.min(a*y[:,:,0]-y[:,:,1]-.5,axis=1)
   pred=val[:,1,j]@(q[1:]+q[0]*pr)
   for i in np.where((ts//86400000==d)&(margin>0)&(pred>0))[0]:
    pool.append((margin[i],i,a,pr,pred[i]))
  if pool:
   _,i,a,pr,b=max(pool,key=lambda u:u[0])
   chosen[i]=pr;actions[i]=a;edges.append(b)
 assert len(edges)>=3
 # Dense finite logits. Their assignments depend on realized rewards.
 z=np.log((1-1e-12)*chosen+1e-12/7)
 probs=softmax(z,axis=1)*q[0]+q[1:]
 full=np.zeros((len(x['t']),2),int)
 s=(val*probs[:,None,None,:]).sum(-1)
 full[ix]=np.array([0,1,-1])[np.concatenate((np.zeros(s.shape[:2]+(1,)),s),axis=2).argmax(2)]
 r=2;out=[]
 for j,row in enumerate(full):
  if j%4==0:r=2
  a=row[r-1]if r else 0;out.append(a);r-=abs(a)
 out=np.array(out)
 assert np.array_equal(out[ix],actions)and abs(out).sum()==len(edges)
 assert np.isfinite(x['pay'][out!=0]).all()
 # Independent date deletion and 12-scenario replay.
 days=x['t'][::4]//86400000;dates=np.unique(days);rows=[]
 for l,t in enumerate([1,250,1000]):
  for fee in [0,.1,.25,.5]:
   v=np.where(out!=0,out*x['pay'][:,l,0]-x['pay'][:,l,1]-fee,0).reshape(-1,4)
   h=0
   for b in v.T[::-1]:h=np.clip(b+ga*h,-4,4)
   worst=np.min([np.array([v.sum(1),h])[:,~np.isin(days,j)].sum(1)for i in range(3)for j in it.combinations(dates,i)],axis=0)
   assert worst.min()>0
   rows.append(dict(panel=k,lag=t,fee=fee,trades=len(edges),calls=int((out==1).sum()),puts=int((out==-1).sum()),cash=worst[0],ndu=worst[1],smallest_gap=min(edges)))
 return rows,out,z
def run():
 tv,rec=bound()
 res=[];data={};obs=[]
 for eps in [1e-5,1e-7,1e-9,1e-11]:
  d=tv+eps;v=theta.copy();v[0]+=d;v[2]-=d
  assert abs(abs(theta-v).sum()/2-d)<1e-14 and v.min()>0
  rows=[]
  for k in 'NDYWXZ':
   x=zones(T,k);a,y,z=witness(v,k,x)
   data[k+'_paths']=y;data[k+'_z']=z
   obs.extend(x['t'][x['ix']]);rows.extend(a)
  assert len(rows)==72
  assert len(set(obs))==1125
  obs=[];res.append(dict(eps=eps,passes=len(rows),min_cash=min(r['cash']for r in rows),min_ndu=min(r['ndu']for r in rows),min_decision_advantage=min(r['smallest_gap'] for r in rows)))
 rec['witnesses']=res
 np.savez_compressed(OUT/'lookup_hindsight.npz',calibration=v,**data)
 (OUT/'joint.json').write_text(json.dumps(rec,indent=2)+'\n')
 save('joint.csv',rows);print(rec)
if __name__=='__main__':run()
