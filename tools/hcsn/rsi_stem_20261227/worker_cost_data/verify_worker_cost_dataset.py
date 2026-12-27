import hashlib,json,datetime as dt
from pathlib import Path
import numpy as np
p=Path('/home/alex/hcsn_stem49878/rsi_worker_cost/hepta_worker_cost_v1.npz')
m=json.loads(p.with_suffix('.manifest.json').read_text())
assert hashlib.sha256(p.read_bytes()).hexdigest()==m['dataset_sha256']
z=np.load(p,allow_pickle=False);n=m['rows'];x=z['features_raw'];fixed=z['features_fixed'];fm=z['feature_mask'];mask=z['duration_mask'];measurement=z['measurement_mask'];split=z['split_id'];y=z['duration_ms'];failed=z['exit_nonzero'];start=z['start_unix_ms'];end=z['end_unix_ms']
assert x.shape==fixed.shape==fm.shape==(n,16)
assert np.isfinite(x).all() and np.isfinite(fixed).all()
assert np.all(np.sum(x[:,:8],axis=1)==1) and np.all((x[:,:8]==0)|(x[:,:8]==1))
assert np.array_equal(fm[:,8:12],x[:,12:16].astype(bool))
assert np.all(x[:,8:12][~fm[:,8:12]]==0)
assert np.all(x[:,10]<=2**53),'Memory-byte raw floats would not preserve exact integers'
expected=x.copy();expected[:,8]=np.log1p(x[:,8]);expected[:,9]/=100.;expected[:,10]=np.log1p(x[:,10]/1048576.);expected[:,11]/=19.
assert np.allclose(fixed,expected.astype(np.float32),rtol=0,atol=0)
assert np.array_equal(mask,z['exit_nonzero_mask']) and np.array_equal(mask,measurement&(split<3))
assert np.all(np.isnan(y[~measurement])) and np.all(failed[~measurement]==-1)
assert np.isfinite(y[mask]).all() and np.all(y[mask]>=0)
assert np.array_equal(y[measurement],(end-start)[measurement].astype(np.float64))
assert np.all((failed[mask]==0)|(failed[mask]==1))
disp=z['disposition'].astype(str)
assert np.all(np.isin(disp[mask],['observed_zero_exit','observed_nonzero_exit']))
assert np.all(failed[mask]==(disp[mask]=='observed_nonzero_exit').astype(np.int8))
names=['train','development','retrospective_test'];rq=[];ex=[];counts={}
for i,name in enumerate(names):
 ix=z[name+'_indices'];assert np.array_equal(ix,np.flatnonzero(mask&(split==i)))
 lo,hi=[int(dt.datetime.fromisoformat(t).timestamp()*1000) for t in m['split_intervals_utc'][name]]
 assert np.all(start[ix]>=lo) and np.all(end[ix]<hi)
 rq.append(set(z['request_group_id'][split==i].tolist()));ex.append(set(z['source_id'][split==i].tolist()))
 counts[name]={'rows':len(ix),'nonzero_exit':int(failed[ix].sum())}
assert all(not(rq[a]&rq[b]) and not(ex[a]&ex[b]) for a,b in [(0,1),(0,2),(1,2)])
assert len(set(z['source_id'].tolist()))==n
r={'verified':True,'dataset_sha256':m['dataset_sha256'],'rows':n,'shape':[n,16],'features_are_exact_whitelisted_deterministic_transforms':True,'missing_and_censored_targets_remain_masked':True,'elapsed_recomputed_from_receipt_times':True,'current_day_audit_excluded':True,'cross_split_request_and_execution_overlap':0,'counts':counts,'no_model_test_metrics_read':True}
out=p.parent/'hepta_worker_cost_v1.verification.json';out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r))
