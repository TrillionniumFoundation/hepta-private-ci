"""Independent replay of all gate-eligible paths. Do not assume valid quotes at exercised slots."""
from menu import *
import collections
def verify():
 v=collections.defaultdict(dict)
 for row in csv.DictReader((R/'full.csv').open()):
  v[row['panel'],row['gate']][int(row['i'])]=row
 total=0;gap=0;known=0
 for (k,g),table in v.items():
  assert len(table)==3**7
  y=u[k+'_outcome'][:,0];ix=s[k+'_ix'];t=s[k+'_t'];p=u[k+'_pay']
  if g.startswith('raw'):
   y=np.full(len(t),-1);y[ix]=s[k+'_z'].argmax(1)
  if g.endswith('priced'):y=np.where(np.isfinite(p[:,:,0]).all(1),y,-1)
  if g.endswith('spread'):y[ix[s[k+'_cost']>np.quantile(s['B_cost'],.95)]]=-1
  # Base-three coding on the direct policy, with an eighth entry reserved for unavailable.
  code=np.array([[(j//3**r)%3-1 for r in range(6,-1,-1)]+[0] for j in range(2187)])
  left=np.full((2187,len(t)//4),2);act=np.zeros((2187,len(t)),np.int8)
  for a in range(4):
   act[:,a::4]=code[:,y[a::4]]*(left>0);left-=abs(act[:,a::4])
  assert left.min()>=0
  unknown=(act!=0).astype(np.int16)@np.sum(~np.isfinite(p[:,:,0]),axis=1)
  assert np.array_equal(unknown,[int(table[j]['unknown'])for j in range(2187)])
  assert np.array_equal((act>0).sum(1),[int(table[j]['call'])for j in range(2187)])
  assert np.array_equal((act<0).sum(1),[int(table[j]['put'])for j in range(2187)])
  d=t[::4]//86400000
  masks=np.array([~np.isin(d,cut)for n in range(3)for cut in it.combinations(np.unique(d),n)],float)
  outcomes=[]
  for lag in range(3):
   ok=~((act!=0)&~np.isfinite(p[:,lag,0])).any(1)
   known+=int(ok.sum())
   for c in [0,.10,.25,.50]:
    z=act[ok]
    cash=np.where(z!=0,z*p[:,lag,0]-p[:,lag,1]-c,0).reshape(len(z),len(d),4)
    w=np.zeros((len(z),len(d)))
    for n in [3,2,1,0]:w=np.minimum(4,np.maximum(-4,cash[:,:,n]+w*15/16))
    a=np.zeros(len(act),bool)
    x=np.minimum((cash.sum(2)@masks.T).min(1),(w@masks.T).min(1))
    a[ok]=x>1e-9;outcomes.append(a)
  assert np.array_equal(np.sum(outcomes,axis=0),[int(table[j]['absolute'])for j in range(2187)])
  total+=len(act)
 assert total==15*2187
 rec=dict(gate_tables=len(v),replays=total,cells=total*12,complete_lags=known,mismatch=0)
 (R/'audit.json').write_text(json.dumps(rec,indent=2)+'\n');print(rec)
if __name__=='__main__':verify()
