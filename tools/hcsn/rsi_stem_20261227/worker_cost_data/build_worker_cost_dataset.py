"""Build retrospective cost features from the frozen, content-free census."""
import collections,datetime as dt,gzip,hashlib,json,re
from pathlib import Path
import numpy as np
from worker_metadata_projection import project
from scan_worker_cost_metadata import ROOT,read_private
D=Path('/home/alex/hcsn_stem49878/rsi_worker_cost')
CLASSES=['python','shell','build_tool','repository_tool','filesystem_inspection','system_tool','other_language_runtime','hepta_binary']
RESOURCES=['timeout_seconds','cpu_quota_percent','memory_max_bytes','nice']
DATES=['2026-12-04T00:00:00+00:00','2026-12-16T00:00:00+00:00','2026-12-21T00:00:00+00:00','2026-12-27T00:00:00+00:00']
CUTS=[int(dt.datetime.fromisoformat(x).timestamp()*1000) for x in DATES]
SPLITS=['train','development','retrospective_test']
def sha(b):return hashlib.sha256(b).hexdigest()
def rows():
 with gzip.open(D/'worker_cost_census_v1.jsonl.gz','rt') as f:
  for line in f:yield json.loads(line)
def digest_ok(x):return isinstance(x,str) and re.fullmatch('[0-9a-f]{64}',x) is not None
def prepartition(t):
 for i in range(3):
  if CUTS[i]<=t<CUTS[i+1]:return i
 return -1
def resource_ok(k,v):
 if v is None:return True
 if type(v)!=int:return False
 if k=='timeout_seconds':return 1<=v<=604800
 if k=='cpu_quota_percent':return 1<=v<=1000
 if k=='memory_max_bytes':return 16777216<=v<=9223372036854775807
 if k=='nice':return 0<=v<=19
 return False
def prepare():
 groups={};execution_ids=set();counts=collections.Counter();logical=hashlib.sha256()
 for r in rows():
  logical.update((json.dumps(r,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode())
  ident=r.get('execution_identity')
  if ident in execution_ids:counts['repeated_physical_execution']+=1
  if ident:execution_ids.add(ident)
  key=r.get('request_digest');start=r.get('start_unix_ms')
  if not digest_ok(key) or type(start)!=int:counts['missing_request_digest_or_start']+=1;continue
  # Missing terminal time has an unknown end. It cannot certify a historical
  # request group as wholly preceding later partitions.
  end=r.get('end_unix_ms');end=end if type(end)==int and end>=start else CUTS[-1]
  # Compare allowed requests by opaque field hashes, never their contents.
  opaque=r.get('request_opaque_field_hashes',{})
  signature=sha(json.dumps({'fields':{k:opaque.get(k) for k in ['args','cwd','env','executable']},'resources':r.get('request_resources')},sort_keys=True).encode())
  if key not in groups:groups[key]={'count':0,'first':start,'last':end,'partitions':set(),'signature':signature,'inconsistent':False}
  g=groups[key];g['count']+=1;g['first']=min(g['first'],start);g['last']=max(g['last'],end);g['partitions'].add(prepartition(start));g['inconsistent']|=g['signature']!=signature
 for g in groups.values():
  p=prepartition(g['first'])
  g['purged']=p<0 or len(g['partitions'])!=1 or g['last']>=CUTS[p+1] or g['inconsistent']
 return groups,counts,logical.hexdigest()

def main():
 manifest=json.loads((D/'worker_cost_census_v1.manifest.json').read_text())
 assert sha((D/'worker_cost_census_v1.jsonl.gz').read_bytes())==manifest['output_sha256']
 groups,diagnostic,logical=prepare();assert logical==manifest['uncompressed_rows_sha256']
 features=[];fixed=[];feature_masks=[];duration=[];failure=[];target_masks=[];split_ids=[];starts=[];ends=[];source_ids=[];request_ids=[];dispositions=[]
 excluded=collections.Counter();kept=collections.Counter();seen=set();request_sets=[set(),set(),set()];physical_sets=[set(),set(),set()]
 for r in rows():
  key=r.get('request_digest');start=r.get('start_unix_ms');identity=r.get('execution_identity');exe=r.get('executable_class');res=r.get('request_resources',{})
  if not digest_ok(key) or key not in groups or type(start)!=int or prepartition(start)<0:excluded['missing_group_or_outside_interval']+=1;continue
  if not r.get('runner_reviewed') or not r.get('start_binding_valid'):excluded['unknown_runner_or_start_binding']+=1;continue
  try:
   start_bytes=read_private(ROOT/r['source_job_id']/'started.json')
   start_identity=project(start_bytes,{'job_id','launch_nonce'})[0]
   nonce=start_identity.get('launch_nonce')
   if sha(start_bytes)!=r['source_hashes'].get('started.json') or start_identity.get('job_id')!=r['source_job_id'] or not isinstance(nonce,str) or re.fullmatch('[0-9a-f]{32}',nonce) is None:raise ValueError('start_identity')
  except Exception:excluded['started_nonce_or_snapshot_mismatch']+=1;continue
  if exe not in CLASSES:excluded['executable_class_not_allowlisted']+=1;continue
  if not all(resource_ok(k,res.get(k)) for k in RESOURCES):excluded['invalid_resource_request']+=1;continue
  if not digest_ok(identity):excluded['missing_physical_identity']+=1;continue
  if identity in seen:excluded['duplicate_physical_execution']+=1;continue
  seen.add(identity)
  g=groups[key];part=3 if g['purged'] else prepartition(start)
  x=[float(exe==c) for c in CLASSES]+[float(res.get(k) or 0) for k in RESOURCES]+[float(res.get(k) is not None) for k in RESOURCES]
  mask=[True]*8+[res.get(k) is not None for k in RESOURCES]+[True]*4
  xf=x.copy();xf[8]=float(np.log1p(x[8]));xf[9]=x[9]/100.;xf[10]=float(np.log1p(x[10]/1048576.));xf[11]=x[11]/19.
  active=bool(r.get('duration_target_mask') and r.get('nonzero_exit_target_mask'))
  y=r.get('target_supervised_wall_elapsed_ms');z=r.get('target_process_nonzero_exit')
  if active:assert type(y)==int and y>=0 and z in (0,1)
  features.append(x);fixed.append(xf);feature_masks.append(mask);duration.append(float(y) if active else float('nan'));failure.append(int(z) if active else -1);target_masks.append(active)
  split_ids.append(part);starts.append(start);ends.append(r.get('end_unix_ms') if type(r.get('end_unix_ms'))==int else -1);source_ids.append(r['source_id']);request_ids.append(sha(('pocket4:'+key).encode()));dispositions.append(r['disposition']);kept[r['disposition']]+=1
  if part<3:request_sets[part].add(key);physical_sets[part].add(identity)
 assert not any(request_sets[a]&request_sets[b] or physical_sets[a]&physical_sets[b] for a,b in [(0,1),(0,2),(1,2)])
 split=np.asarray(split_ids,dtype=np.int8);active=np.asarray(target_masks,dtype=np.bool_);y=np.asarray(duration,dtype=np.float64);z=np.asarray(failure,dtype=np.int8)
 indices={s:np.flatnonzero((split==i)&active).astype(np.int64) for i,s in enumerate(SPLITS)}
 assert all(len(v)>0 for v in indices.values()),'Strict fixed split lacks active labels; do not relax intervals'
 for i,s in enumerate(SPLITS):
  for index in indices[s]:assert CUTS[i]<=starts[index]<=ends[index]<CUTS[i+1]
 stats={}
 for i,s in enumerate(SPLITS):
  ix=indices[s]
  stats[s]={'all_rows':int((split==i).sum()),'active_duration_labels':len(ix),'observed_nonzero_exits':int(z[ix].sum()),'observed_zero_exits':int((z[ix]==0).sum()),'duration_ms_quantiles':{str(q):float(np.quantile(y[ix],q)) for q in [0,.25,.5,.75,.95,.99,1]},'first_start_unix_ms':min(starts[j] for j in ix),'last_terminal_unix_ms':max(ends[j] for j in ix)}
  stats[s]['unique_request_groups_with_labels']=len({request_ids[j] for j in ix})
  stats[s]['executable_class_counts']=dict(collections.Counter(CLASSES[int(np.argmax(features[j][:8]))] for j in ix))
 meta={
  'schema_version':1,'dataset_kind':'retrospective_hepta_supervised_execution_cost',
  'source_host':'pocket4','source_census_sha256':manifest['output_sha256'],'source_row_bytes_sha256':logical,
  'physical_execution_identity':'host+job_id+launch_nonce digest; repeated physical observations removed only',
  'request_group_identity':'archived full request_digest, grouped with host; exact request-content repeats retained within a split',
  'request_digest_contract_source':'TrillionniumFoundation/hepta-runtime@ba4ff924efcf02d166394bf6da010631de2f4eac/src/mcp/runtime/jobs.rs',
  'request_digest_contract_blob':'ea8699e69bb654988a78eb70e4a04bd4e2ac4aaa',
  'request_digest_recomputed_from_private_content':False,'historical_upstream_binary_identity_verified':False,
  'candidate_filter_note':'Directory ID contains controller creation time; actual split and duration use worker start/exit wall-clock. No controller-to-worker queue-time target is inferred.',
  'runner_sha256_reviewed':'65564ce756f3a341def2cf34b2c0d54ef3e75960923c6002c4c56db13564ebf1',
  'rows':len(features),'unique_physical_executions':len(seen),'source_candidate_count':manifest['candidate_count'],
  'request_group_count_in_census':len(groups),'repeated_request_groups':sum(g['count']>1 for g in groups.values()),
  'repeated_request_executions_above_one_per_group':sum(g['count']-1 for g in groups.values()),
  'request_groups_purged':sum(g['purged'] for g in groups.values()),'request_groups_with_inconsistent_nonstdin_fields':sum(g['inconsistent'] for g in groups.values()),
  'excluded_rows':dict(excluded),'census_diagnostics':dict(diagnostic),'included_dispositions':dict(kept),
  'split_intervals_utc':{s:[DATES[i],DATES[i+1]] for i,s in enumerate(SPLITS)},'split_codes':{'train':0,'development':1,'retrospective_test':2,'purged':3},
  'split_statistics':stats,'purged_rows':int((split==3).sum()),'measurement_qualified_rows':int(active.sum()),'usable_labels_after_group_and_time_purge':int((active&(split<3)).sum()),
  'cross_split_request_group_intersections':[0,0,0],'cross_split_physical_execution_intersections':[0,0,0],
  'feature_raw_columns':['exe_'+x for x in CLASSES]+RESOURCES+['present_'+x for x in RESOURCES],
  'feature_raw_units':['boolean']*8+['seconds','percent','bytes','nice_adjustment']+['boolean']*4,
  'feature_fixed_transform':'onehots unchanged; timeout log1p(seconds); CPU quota /100; memory log1p(MiB); nice /19; presence bits unchanged',
  'feature_statistics_fit':False,'normalization_requirement':'Any later fitted normalization must use train_indices only',
  'missing_resource_encoding':'zero placeholder with feature_mask false and separate presence bit; not an observed zero resource request',
  'targets':{'duration_ms':'supervisor exit receipt wall-clock minus durable start wall-clock; includes setup/output-drain/fsync','exit_nonzero':'authoritative observed process exit code !=0 on non-censored fully durable receipts'},
  'censored_or_unknown_targets':'duration NaN, exit_nonzero -1, masks false; no zero reward substitution',
  'purged_targets':'actual measurements retained for audit, training/evaluation masks false; no split indices include them',
  'family_alignment':['PRED','CTRL'],'role_alignment':['Predictor','Router'],
  'task_utility_labels':0,'counterfactual_routing_labels':0,'production_replay_receipt_verified':False,
  'limitations':['Mixed underlying workloads; only Hepta supervisor cost metadata is modeled','Exact child runtime, CPU/GPU usage, peak memory and task utility are not observed','Wall-clock elapsed can be affected by unobserved clock adjustments','Group separation covers known request content, not unknown multi-request user-task episodes','Archived request digests are used under the reviewed contract; private request/stdin contents were not reread to recompute them','Retrospective historical source, not a prospective experiment','One host only; requested resource caps are not independently measured utilization'],
 }
 target=D/'hepta_worker_cost_v1.npz'
 if target.exists():raise RuntimeError('final dataset exists; do not overwrite frozen bytes')
 usable=active&(split<3)
 arrays={'features_raw':np.asarray(features,dtype=np.float64),'features_fixed':np.asarray(fixed,dtype=np.float32),'feature_mask':np.asarray(feature_masks,dtype=np.bool_),'duration_ms':y,'exit_nonzero':z,'duration_mask':usable,'exit_nonzero_mask':usable,'measurement_mask':active,'split_id':split,'start_unix_ms':np.asarray(starts,dtype=np.int64),'end_unix_ms':np.asarray(ends,dtype=np.int64),'source_id':np.asarray(source_ids,dtype='S64'),'request_group_id':np.asarray(request_ids,dtype='S64'),'disposition':np.asarray(dispositions,dtype='S40'),'metadata_json':np.asarray(json.dumps(meta,sort_keys=True))}
 arrays.update({s+'_indices':ix for s,ix in indices.items()})
 assert np.isfinite(arrays['features_raw']).all() and np.isfinite(arrays['features_fixed']).all()
 assert np.isfinite(y[usable]).all() and ((z[usable]==0)|(z[usable]==1)).all()
 np.savez_compressed(target,**arrays)
 meta.update(dataset_path=str(target),dataset_bytes=target.stat().st_size,dataset_sha256=sha(target.read_bytes()),builder_sha256=sha(Path(__file__).read_bytes()))
 (D/'hepta_worker_cost_v1.manifest.json').write_text(json.dumps(meta,indent=2)+'\n')
 print(json.dumps({'completed':True,**meta}),flush=True)
if __name__=='__main__':main()
