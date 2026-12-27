"""Independent output/source-snapshot verification; no models or old test reads."""
from pathlib import Path
import hashlib,json,math,re,zipfile
import numpy as np

ROOT=Path('/home/alex/hcsn_stem49878/worker_observer_v1/replay_20261227_v1')
CLASSES=['python','shell','build_tool','repository_tool','filesystem_inspection','system_tool','other_language_runtime','hepta_binary']
def sha_file(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()

def history_memberships(protocol):
 """Independently read only TRAIN/dev index and selected opaque-ID bytes."""
 binding=protocol['historical_overlap'];path=Path(binding['source_npz'])
 assert sha_file(path)==binding['sha256']
 answer={};audit=[]
 with zipfile.ZipFile(path) as archive:
  for partition in ('train','development'):
   with archive.open(partition+'_indices.npy') as f:
    ids=np.lib.format.read_array(f,allow_pickle=False)
   assert ids.ndim==1 and np.issubdtype(ids.dtype,np.integer)
   assert np.all(ids[1:]>ids[:-1]) and np.all(ids>=0)
   audit.append({'member':partition+'_indices.npy','rows':len(ids)})
   for field in ('request_group_id','source_id'):
    with archive.open(field+'.npy') as f:
     version=np.lib.format.read_magic(f)
     assert version in ((1,0),(2,0))
     read_header=np.lib.format.read_array_header_1_0 if version==(1,0) else np.lib.format.read_array_header_2_0
     shape,fortran,dtype=read_header(f)
     assert len(shape)==1 and not fortran and dtype==np.dtype('S64')
     origin=f.tell();values=set()
     for index in ids:
      assert index<shape[0]
      f.seek(origin+int(index)*64);raw=f.read(64)
      assert len(raw)==64
      value=raw.rstrip(b'\x00').decode('ascii')
      assert re.fullmatch(r'[0-9a-f]{64}',value)
      values.add(value)
    answer[partition+'_'+field]=values
    audit.append({'member':field+'.npy','selected_partition':partition,'rows':len(ids)})
 return answer,audit

def verify_id_memberships(z,starts,freeze,history):
 digest=lambda text:hashlib.sha256(text.encode()).hexdigest()
 future=lambda s:s['sequence']>freeze['observer_sequence_exclusive_cutoff'] and s['observer_monotonic_ns']>freeze['freeze_monotonic_ns']
 group=lambda s:digest('pocket4:'+s['request_group_id']) if isinstance(s.get('request_group_id'),str) and re.fullmatch(r'[0-9a-f]{64}',s['request_group_id']) else ''
 prior={group(s) for s in starts.values() if not future(s)}-{''}
 for i,seq in enumerate(z['start_sequence']):
  s=starts[int(seq)];source=digest('pocket4:'+s['job_id']);gid=group(s)
  execution=hashlib.sha256(json.dumps(['pocket4',s['job_id'],s['launch_nonce']],separators=(',',':')).encode()).hexdigest()
  for key,expected in (('source_id',source),('request_group_id',gid),('execution_id',execution)):
   assert z[key][i].decode()==expected,(key,'identity mismatch')
  expected={
   'historical_train_group_overlap':gid in history['train_request_group_id'],
   'historical_development_group_overlap':gid in history['development_request_group_id'],
   'prefreeze_observer_group_overlap':gid in prior,
   'historical_train_or_development_execution_overlap':source in (history['train_source_id']|history['development_source_id'])}
  for key,value in expected.items():assert bool(z[key][i])==value,(key,'membership mismatch')

def main():
 p=ROOT/'worker_prospective_replay_v1.npz';manifest=json.loads(p.with_suffix('.manifest.json').read_text());protocol=json.loads((ROOT/'protocol.json').read_text());freeze=json.loads((ROOT/'freeze_receipt.json').read_text())
 assert sha_file(p)==manifest['dataset_sha256']
 assert sha_file(ROOT/'protocol.json')==freeze['protocol_sha256']==manifest['protocol_sha256']
 capture=Path(protocol['capture_dir']);summary=json.loads((capture/'summary.json').read_text());assert sha_file(capture/'events.jsonl')==summary['events_sha256']==manifest['source_events_sha256']
 starts={};terms={};terminal_by_job={};quarantined=set()
 with (capture/'events.jsonl').open() as f:
  for line in f:
   r=json.loads(line)
   if r['event']=='start_observed':starts[r['sequence']]=r
   elif r['event']=='terminal_observed':terms[r['sequence']]=r;terminal_by_job[r['job_id']]=r
   elif r['event']=='job_quarantined':quarantined.add(r['job_id'])
 expected={k for k,v in starts.items() if k>freeze['observer_sequence_exclusive_cutoff'] and v['observer_monotonic_ns']>freeze['freeze_monotonic_ns']}
 history,history_audit=history_memberships(protocol)
 with np.load(p,allow_pickle=False) as z:
  n=len(z['source_id']);seq=z['start_sequence'];assert set(seq.tolist())==expected and len(seq)==len(expected)
  assert z['features_raw'].shape==z['feature_mask'].shape==(n,16) and len(set(z['execution_id'].tolist()))==n
  mask=z['duration_mask'];measured=z['measurement_mask'];assert np.array_equal(mask,z['exit_nonzero_mask'])
  assert np.array_equal(z['primary_indices'],np.flatnonzero(mask))
  novel=mask&~(z['historical_train_group_overlap']|z['historical_development_group_overlap']|z['prefreeze_observer_group_overlap'])
  assert np.array_equal(z['new_group_mask'],novel) and np.array_equal(z['new_group_indices'],np.flatnonzero(novel))
  assert np.all(z['historical_test_overlap']==-1)
  assert np.isnan(z['duration_ms'][~measured]).all() and np.isnan(z['log_duration'][~measured]).all() and np.all(z['exit_nonzero'][~measured]==-1)
  verify_id_memberships(z,starts,freeze,history)
  for i,k in enumerate(seq):
   s=starts[int(k)];raw=np.zeros(16);fm=np.ones(16,bool)
   if s['executable_class'] in CLASSES:raw[CLASSES.index(s['executable_class'])]=1
   else:fm[:8]=False
   for j,name in enumerate(['timeout_seconds','cpu_quota_percent','memory_max_bytes','nice']):
    v=s['request_resources'][name];present=type(v)==int;raw[8+j]=v if present else 0;raw[12+j]=int(present);fm[8+j]=present
   assert np.array_equal(raw,z['features_raw'][i]) and np.array_equal(fm,z['feature_mask'][i])
   fixed=raw.copy();fixed[8]=np.log1p(raw[8]) if raw[8]>=0 else np.nan;fixed[9]/=100.;fixed[10]=np.log1p(raw[10]/1048576.) if raw[10]>=0 else np.nan;fixed[11]/=19.
   assert np.array_equal(fixed.astype(np.float32),z['features_fixed'][i],equal_nan=True)
   valid=s['executable_class'] in CLASSES and isinstance(s.get('request_group_id'),str) and bool(re.fullmatch(r'[0-9a-f]{64}',s['request_group_id']))
   for j,(lo,hi) in enumerate([(1,604800),(1,1000),(16777216,2**63-1),(0,19)]):
    value=s['request_resources'][['timeout_seconds','cpu_quota_percent','memory_max_bytes','nice'][j]]
    if type(value)==int:valid=valid and lo<=value<=hi and int(float(value))==value
   assert bool(z['input_valid'][i])==valid
   terminal=terminal_by_job.get(s['job_id']);normal=bool(terminal and terminal['disposition'] in ('normal_zero_exit','normal_nonzero_exit') and s['job_id'] not in quarantined)
   assert bool(measured[i])==normal
   expected_mask=bool(normal and valid and s['predictable_episode_candidate'] and terminal['normal_supervised_target_eligible'] and not z['historical_train_or_development_execution_overlap'][i] and summary['gap_free_duration_complete'])
   assert bool(mask[i])==expected_mask
   assert z['source_start_record_sha256'][i].decode()==s['record_sha256']
   assert int(z['producer_start_unix_ms'][i])==(s['producer_start_unix_ms'] if type(s['producer_start_unix_ms'])==int else -1)
   assert int(z['start_observed_monotonic_ns'][i])==s['observer_monotonic_ns']>freeze['freeze_monotonic_ns']
   if measured[i]:
    t=terms[int(z['label_sequence'][i])];assert t['launch_nonce']==s['launch_nonce'] and t['job_id']==s['job_id']
    ms=t['producer_terminal_unix_ms']-s['producer_start_unix_ms'];assert z['duration_ms'][i]==ms and z['log_duration'][i]==math.log1p(ms/1000.)
    assert z['exit_nonzero'][i]==int(t['observed_exit_code']!=0) and z['source_terminal_record_sha256'][i].decode()==t['record_sha256']
   if mask[i]:
    assert s['predictable_episode_candidate'] and z['input_valid'][i] and summary['gap_free_duration_complete']
    assert int(k)<int(z['first_terminal_presence_sequence'][i])<int(z['label_sequence'][i])
    assert z['label_observed_monotonic_ns'][i]>=z['start_observed_monotonic_ns'][i]
    assert not z['historical_train_or_development_execution_overlap'][i] and measured[i]
  result={'verified':True,'dataset_sha256':manifest['dataset_sha256'],'rows':n,'primary_labeled_executions':int(mask.sum()),'new_group_labeled_executions':int(novel.sum()),'excluded_prefix_and_cutoff_verified':True,'raw_inputs_exactly_equal_first_seen_START':True,'label_availability_and_units_verified':True,'censored_unknown_masking_verified':True,'new_group_mask_formula_verified':True,'opaque_id_mappings_independently_reconstructed':True,'historical_and_prefreeze_memberships_independently_recomputed':True,'historical_metadata_read_audit':history_audit,'old_worker_test_read':False,'models_run':0,'verification_script_sha256':sha_file(__file__)}
 out=ROOT/'worker_prospective_replay_v1.verification.json'
 with out.open('x') as f:json.dump(result,f,indent=2);f.write('\n')
 print(json.dumps(result))

if __name__=='__main__':main()
