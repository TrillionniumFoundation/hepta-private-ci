"""Exhaust every common availability threshold with a fixed 7-bin direction rule."""
from menu import *
pred=load_path=P.parent/'path'/'results'/'predictions.npz'
assert hashlib.sha256(pred.read_bytes()).hexdigest()=='bceecf0fc8447c3949136f24f0f5fc07e652c158e1abde00c7404a6eb69e7186'
a=np.load(pred,allow_pickle=False)
def gate(k,method):
 ix=s[k+'_ix'];t=s[k+'_t'];q=np.full(t.shape,-np.inf)
 if method=='spread':q[ix]=-s[k+'_cost']
 else:q[ix]=a[k+'__'+method+'__liquidity'][:,0]
 return q
def value(k,q,cuts,source):
 t=s[k+'_t'];ix=s[k+'_ix'];pay=u[k+'_pay'];y=u[k+'_outcome'][:,0].copy()
 if source!='oracle':
  y[ix]=s[k+'_z'].argmax(1)if source=='raw'else a[k+'__direct_full__outcome'][:,:7].argmax(1)
 act=label[y][None,:]*((y[None,:]>=0)&(q[None,:]>=cuts[:,None]))
 z=act.reshape(len(act),-1,4)
 act=np.where(np.cumsum(z!=0,axis=-1)<=2,z,0).reshape(act.shape)
 res=stress(act,t,pay)
 res['dual']=(res['absolute']==12)&(res['call']>0)&(res['put']>0)
 return res
def run():
 out=[];full=[]
 for m in ['spread','direct_full','no_trend','bp_104729','adam_head','kernel','linear','no_liquidity']:
  q={k:gate(k,m)for k in 'BCF'}
  levels=np.concatenate([v[np.isfinite(v)]for v in q.values()])
  # Include both boundaries, preserve ties.
  grid=np.unique(np.r_[levels,levels.max()+1,.9 if m!='spread'else -np.quantile(s['B_cost'],.95)])
  for typ in ['oracle','raw','path']:
   r={k:value(k,q[k],grid,typ)for k in 'BCF'}
   at=np.searchsorted(grid,.9 if m!='spread'else -np.quantile(s['B_cost'],.95))
   hits=np.flatnonzero(r['B']['dual']&r['C']['dual']&r['F']['dual'])
   # Break ties at the largest actual score in B and select using B only.
   ix=np.flatnonzero(r['B']['dual']&np.isin(grid,q['B']))
   best=ix[np.argmax(r['B']['worst'][ix])] if len(ix)else len(grid)-1
   record=dict(method=m,price=typ,cuts=len(grid),common_both=len(hits),selected=grid[best])
   for k,j in r.items():
    record[k+'_any']=int(j['absolute'].max())
    record[k+'_dual']=int(j['dual'].sum())
    record[k+'_selected']=int(j['absolute'][best])
    record[k+'_original']=int(j['absolute'][at])
    for i,h in enumerate(grid):
     full.append(dict(method=m,price=typ,panel=k,threshold=h,absolute=j['absolute'][i],call=j['call'][i],put=j['put'][i],unknown=j['unknown'][i]))
   out.append(record)
 write('cuts.csv',out);write('all_cuts.csv',full)
if __name__=='__main__':run()
