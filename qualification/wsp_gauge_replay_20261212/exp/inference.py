"""Independent local audit of aggregate comparisons with shared permutations and date blocks."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
import numpy as np,pandas as pd,json,hashlib
from scipy.special import softmax,log_softmax
root=Path(__file__).resolve().parents[1];D=root/'evidence';R=root/'results'
def read(k):return np.load(D/(k+'.npz'))
e=read('edits');f=read('family');s=read('score');m=json.loads(str(e['meta']));a=read('second')
i=e['ix'];good=s['y'][i]>=0
d=s['day'][i][good];labels=s['y'][i][good]
days=np.unique(d);L=(days[:,None]==d).astype(float);count=L.sum(1)
Q=pd.read_csv(R/'quality.csv');Z=f['score'][:114,177:][:,good].astype('float64')
P=softmax(Z,axis=2);xi=np.arange(len(labels))
decision=Z.argmax(2)
assert np.all(decision==decision[113])
# Convex KKT directional derivatives from candidate #60 to each alternative.
full=[]
for tag,z,y in [('early',f['score'][:114,:177].astype(float),f['y']),('later',Z,labels)]:
 p=softmax(z,axis=2);ids=np.arange(len(y))
 dd=z-z[60];dp=p[:,ids,y]/p[60,ids,y]
 for kind,g in [('prob',1-dp.mean(1)),('logit',((p[60]*dd).sum(2)-dd[:,ids,y]).mean(1))]:
  assert np.delete(g,60).min()>0
  full.append({'phase':tag,'mix':kind,'direction_min_excl_self':float(np.delete(g,60).min()),'winner':60})
(R/'derivative.json').write_text(json.dumps(full,indent=2))
# Multivariate paired permutation diagnostic for the fixed menu, conditioned on class frequencies by day.
names=list(m['names'])+json.loads(str(a['meta']))['names']
z=np.concatenate([e['score'],a['score']])[:,good].astype(float)
z-=z.mean(2,keepdims=True)
for group in L.astype(bool):z[:,group]-=z[:,group].mean(1,keepdims=True)
denom=np.zeros(len(z))
for group in L.astype(bool):
 b=z[:,group][:,:,labels[group]]
 b-=b.mean(2,keepdims=True)
 if b.shape[1]>1:denom+=(b*b).sum((1,2))/(b.shape[1]-1)
active=denom>1.e-8
z=z[active];tags=np.asarray(names)[active];scale=np.sqrt(denom[active])
rng=np.random.default_rng(8952);runs=9999
prm=np.tile(labels,(runs+1,1))
for sel in L.astype(bool):
 prm[1:,sel]=rng.permuted(prm[1:,sel],axis=1)
scores=np.empty((len(prm),len(z)))
for j in range(0,len(prm),200):
 v=np.eye(7)[prm[j:j+200]].reshape(-1,z.shape[1]*7)
 scores[j:j+200]=v@z.reshape(len(z),-1).T/scale
# Matrix multiplication can perturb ties. Within 1e-10 count ties against the candidate.
raw=(scores>=scores[0]-1.e-10).mean(0)
adj=(scores.max(1)[:,None]>=scores[0]-1.e-10).mean(0)
rows=pd.DataFrame(dict(name=tags,z=scores[0],individual=raw,menu_max=adj))
rows.to_csv(R/'permutation.csv',index=False)
print(full);print(rows.nlargest(6,'z').round(5).to_string(index=False))
assert np.allclose(z[np.where(tags=='source')[0][0]],Z[-1]-Z[-1].mean(1,keepdims=True)-(L.T/count)@(L@(Z[-1]-Z[-1].mean(1,keepdims=True))))
assert np.allclose(Q.loc[(Q.readout=='raw')&Q.name.isin(['source','biasOnly']),'pair_excess'].values,Q.loc[(Q.readout=='raw')&(Q.name=='source'),'pair_excess'].values[0])
# Same-day conditional pair CE, cluster resampling independent calendar blocks as a sensitivity analysis.
g=pd.read_csv(R/'days.csv');idx=np.triu_indices(len(labels),1)
x,y=idx;ok=(d[x]==d[y])&(labels[x]!=labels[y]);cnt=np.array([(d[x][ok]==a).sum() for a in days])
assert cnt.sum()==6523
piv=g[g.readout=='raw'].pivot(index='name',columns='day',values='pair')
x=piv.to_numpy()*cnt
rng=np.random.default_rng(28952)
B=rng.multinomial(10,np.ones(10)*.1,size=20000)
keep=B@cnt>0;B=B[keep];U=B@x.T/(B@cnt)[:,None]
df=pd.DataFrame(dict(name=piv.index,mean=x.sum(1)/cnt.sum(),lo=np.percentile(U,2.5,axis=0),hi=np.percentile(U,97.5,axis=0),improved_days=(x<0).sum(1)))
df.to_csv(R/'pair_days.csv',index=False)
print(df[df.name.isin(['source','BPce256_raw_0.4128','LS_raw_0.129','ext_within_global_bound1'])])
a=g[g.readout=='raw'];z=a[a.name.str.startswith('checkpoint')].groupby('day').tangent.max().to_numpy()@count
assert z<0
print('daywise oracle tangent',z/len(d))
assert abs(z/len(d)-json.loads((R/'hull.json').read_text())['best_daily_linear_tangent_raw'])<1.e-10
