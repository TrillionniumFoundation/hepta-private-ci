"""Information controls, never represented as forecasts."""
import numpy as np,itertools as it,csv,os,json,hashlib
from pathlib import Path
P=Path(__file__).resolve().parent
D=Path(os.getenv('R16_DEVICE',P.parent/'device'))
R=Path(os.getenv('R16_MENU',P/'results'));R.mkdir(exist_ok=True)
def load(n,h):
 f=D/n;assert hashlib.sha256(f.read_bytes()).hexdigest()==h
 return np.load(f,allow_pickle=False)
s=load('new.npz','1bc69f7c57198431b5fece813609f05d97ec54c895f57cf65a3c0481fa678e87')
u=load('settlements.npz','707a50ee0f092a9b00eeb0610e5553ba7c4b6f53fba68dd608e42874889c46d3')
# One fixed action per available class. Invalid class maps to WAIT.
arms=np.asarray(list(it.product([-1,0,1],repeat=7)),dtype='i1')
label=np.array([-1,-1,-1,0,1,1,1])
main=np.flatnonzero((arms==label).all(1)).item()
def write(name,rows):
 with open(R/name,'w',newline='')as f:
  q=csv.DictWriter(f,list(rows[0]),lineterminator='\n');q.writeheader();q.writerows(rows)
def actions(y,g):
 a=arms[:,np.maximum(0,y)]*(g&(y>=0))
 # First two requested exercises per hour.
 z=a.reshape(len(arms),-1,4)
 act=np.where(np.cumsum(z!=0,axis=-1)<=2,z,0).reshape(a.shape)
 assert not (act[:,y<0]!=0).any()
 return act
def stress(path,t,pay):
 d=t//86400000;ds=np.unique(d)
 # Sum after worst deletion of up to two UTC dates. Use the two largest positive totals.
 def floor(x):
  r=x.reshape(len(path),-1)
  v=np.stack([r[:,d[::4]==e].sum(1)for e in ds],1)
  assert len(ds)>=3
  return v.sum(1)-np.partition(np.maximum(v,0.),-2,axis=1)[:,-2:].sum(1)
 cc=(path==1).sum(1);pp=(path==-1).sum(1)
 cells=[];bad=[];mins=[];use=[]
 for j in range(3):
  mask=np.isfinite(pay[:,j,0]);assert np.array_equal(mask,np.isfinite(pay[:,j,1]))
  miss=((path!=0)&~mask).sum(1);bad.append(miss)
  r=np.where(path!=0,pay[:,j,0]*path-pay[:,j,1],0.)
  for fee in (0,.1,.25,.5):
   reward=(r-fee*(path!=0)).reshape(len(path),-1,4)
   val=0.
   for x in reward.transpose(2,0,1)[::-1]:
    val=np.nan_to_num(np.clip(x+15/16*val,-4,4),nan=-4.)
   cash=floor(np.nansum(reward,axis=2));low=floor(val)
   if j==1 and fee==.1:use=[np.nansum(reward,axis=(1,2)),val.sum(1)]
   margin=np.minimum(cash,low)
   mins.append(np.where(miss==0,margin,-np.inf))
   cells.append((miss==0)&(margin>1e-9))
 return dict(call=cc,put=pp,unknown=np.stack(bad).sum(0),known=use[0],lo=use[1],absolute=np.sum(cells,0),worst=np.min(mins,0))
def fold(k):
 ix=s[k+'_ix'];t=s[k+'_t'];pay=u[k+'_pay'];target=u[k+'_outcome'][:,0]
 assert all(t[::4]//86400000==t[3::4]//86400000)
 assert (target[np.setdiff1d(np.arange(len(t)),ix)]==-1).all()
 q=np.zeros(len(t),bool);q[ix]=True
 z=np.full(len(t),-1);z[ix]=s[k+'_z'].argmax(1)
 x=np.full(len(t),np.inf);x[ix]=s[k+'_cost']
 mask=q&np.isfinite(pay).all((1,2))
 outcomes={}
 for a,y,g in [('raw_argmax',z,q),('oracle7',target,q),('oracle7_priced',target,mask),('raw_argmax_priced',z,mask),
               ('oracle7_spread',target,x<=np.quantile(s['B_cost'],.95))]:
  act=actions(y,g)
  outcomes[a]=stress(act,t,pay)
  if a.startswith('oracle7'):
   for hour in range(len(t)//4):
    begin=4*hour;count=0
    for j in range(begin,begin+4):
     h=label[y[j]] if y[j]>=0 and g[j]and count<2 else 0
     count+=abs(h);assert act[main,j]==h
 return outcomes
def run():
 tabs={k:fold(k)for k in 'BCF'}
 allrows=[];choice=[];brief=[]
 def number(x):return None if not np.isfinite(x)else x.item()
 for typ in tabs['B']:
  keep=np.ones(len(arms),bool);prev=None
  for k,T in tabs.items():
   t=T[typ];dual=(t['call']>0)&(t['put']>0);ok=t['absolute']==12
   keep&=ok&dual
   b=np.flatnonzero(ok&dual)
   idx=int(b[np.argmax(t['worst'][b])])if len(b)else None
   brief.append(dict(panel=k,gate=typ,eligible=int((t['unknown']==0).sum()),eligible_both=int(((t['unknown']==0)&dual).sum()),absolute=int(ok.sum()),dual=int(len(b)),through_here=int(keep.sum()),max_cells=int(t['absolute'].max()),perfect_rule=int(t['absolute'][main])))
   for name,i in [('direction',main),('same_panel_best',idx),('prior_panel_best',prev)]:
    if i is None:continue
    choice.append(dict(panel=k,gate=typ,select=name,i=i,policy=''.join('WCP'[int(j)]for j in arms[i]),**{n:number(a[i])for n,a in t.items()}))
   prev=idx
   for j in range(len(arms)):
    allrows.append(dict(panel=k,gate=typ,i=j,**{n:number(a[j])for n,a in t.items()}))
 write('diagnostics.csv',brief);write('picked.csv',choice);write('full.csv',allrows)
if __name__=='__main__':run()
