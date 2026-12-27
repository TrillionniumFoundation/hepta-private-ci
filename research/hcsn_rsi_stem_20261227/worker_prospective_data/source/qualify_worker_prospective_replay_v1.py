"""Synthetic qualification of prospective cutoff/mask/overlap rules only."""
from pathlib import Path
import hashlib,json,tempfile,zipfile
from unittest.mock import patch
import numpy as np
import export_worker_prospective_replay_v1 as e
import verify_worker_prospective_replay_v1 as v

def start(job,seq,mono,group,candidate=True):
 nonce='1'*32
 return {'job_id':job,'launch_nonce':nonce,'execution_id':e.sha(e.canonical(['pocket4',job,nonce])),'request_group_id':e.sha(group.encode()),'sequence':seq,'observer_monotonic_ns':mono,'observer_wall_unix_ns':mono+1000,'producer_start_unix_ms':10,'executable_class':'python','request_resources':{'timeout_seconds':30,'cpu_quota_percent':25,'memory_max_bytes':268435456,'nice':19},'resource_field_available':{'timeout_seconds':True,'cpu_quota_percent':True,'memory_max_bytes':True,'nice':True},'predictable_episode_candidate':candidate,'record_sha256':e.sha(('start'+job).encode())}

def end(s,censor=False,first_before=False):
 seq=s['sequence'];m=s['observer_monotonic_ns'];first={'sequence':seq-1 if first_before else seq+1,'observer_monotonic_ns':m-1 if first_before else m+1}
 t={'job_id':s['job_id'],'launch_nonce':s['launch_nonce'],'model_prediction_made':False,'sequence':seq+2,'observer_monotonic_ns':m+2,'observer_wall_unix_ns':m+1002,'start_observation_sequence':seq,'first_terminal_presence_sequence':first['sequence'],'producer_terminal_unix_ms':110,'disposition':'timeout_censored' if censor else 'normal_zero_exit','normal_supervised_target_eligible':s['predictable_episode_candidate'] and not censor,'normal_supervisor_elapsed_ms':None if censor else 100,'normal_exit_nonzero':None if censor else 0,'observed_exit_code':124 if censor else 0,'terminal_flags':{'output_complete':True,'output_durable':True,'timed_out':censor,'cancelled':False,'status_authoritative':None,'effect_outcome_unknown':False},'record_sha256':e.sha(('end'+s['job_id']).encode())}
 return t,first

def main():
 starts={};terms={};presence={};hist={'train_request_group_id':set(),'development_request_group_id':set(),'train_source_id':set(),'development_source_id':set()}
 specs=[('past',3,90,'prefix',True),('fresh',10,110,'new',True),('prefix_repeat',20,120,'prefix',True),('train_repeat',30,130,'trained',True),('timeout',40,140,'censored',True),('short',50,150,'short',False),('pending',60,160,'pending',True),('equal_sequence',4,170,'boundary',True),('equal_time',80,100,'boundary2',True),('invalid',90,180,'invalid',True),('physical_repeat',100,190,'physical',True),('missing_resource',110,200,'missing',True),('missing_start_time',120,210,'missing_start_time',False)]
 for job,seq,mono,group,candidate in specs:
  s=start(job,seq,mono,group,candidate);starts[job]=s
  if job not in ('pending','missing_start_time'):terms[job],presence[job]=end(s,censor=job=='timeout',first_before=job=='short')
 starts['invalid']['request_resources']['cpu_quota_percent']=0
 starts['missing_resource']['request_resources']['memory_max_bytes']=None;starts['missing_resource']['resource_field_available']['memory_max_bytes']=False
 starts['missing_start_time']['producer_start_unix_ms']=None
 hist['train_request_group_id'].add(e.sha(('pocket4:'+starts['train_repeat']['request_group_id']).encode()));hist['train_source_id'].add(e.sha(b'pocket4:physical_repeat'))
 freeze={'observer_sequence_exclusive_cutoff':4,'freeze_monotonic_ns':100};summary={'gap_free_duration_complete':True}
 rows,audit=e.construct_rows(starts,terms,presence,{},summary,freeze,hist);arrays=e.array_pack(rows);by_id={r['execution_id']:r for r in rows};get=lambda k:by_id[starts[k]['execution_id']]
 checks={
  'strict_both_cutoffs':all(r['start_sequence']>4 and r['start_observed_monotonic_ns']>100 for r in rows),
  'all_pre_cutoff_and_equal_boundary_rows_excluded':all(starts[k]['execution_id'] not in by_id for k in ('past','equal_sequence','equal_time')),
  'new_normal_execution_primary_and_secondary':get('fresh')['duration_mask'] and get('fresh')['new_group_mask'],
  'repeated_group_preserves_physical_primary_but_not_novel':all(get(k)['duration_mask'] and not get(k)['new_group_mask'] for k in ('prefix_repeat','train_repeat')),
  'censored_and_pending_labels_are_unknown':all(not get(k)['duration_mask'] and np.isnan(get(k)['duration_ms']) and get(k)['exit_nonzero']==-1 for k in ('timeout','pending')),
  'completed_short_job_not_scored':not get('short')['duration_mask'],
  'invalid_input_not_repaired_or_scored':not get('invalid')['input_valid'] and not get('invalid')['duration_mask'],
  'historical_physical_execution_excluded':not get('physical_repeat')['duration_mask'],
  'missing_resource_has_zero_false_mask_and_presence':get('missing_resource')['features_raw'][10]==0 and not get('missing_resource')['feature_mask'][10] and get('missing_resource')['features_raw'][14]==0,
  'missing_start_time_has_explicit_sentinel_and_no_label':get('missing_start_time')['producer_start_unix_ms']==-1 and not get('missing_start_time')['duration_mask'],
  'all_unknown_log_targets_are_nan':np.isnan(arrays['log_duration'][~arrays['measurement_mask']]).all(),
  'old_test_overlap_stays_unknown':np.all(arrays['historical_test_overlap']==-1),
  'duration_units_and_transform':get('fresh')['duration_ms']==100 and get('fresh')['log_duration']==np.log1p(.1),
  'numeric_arrays_have_no_object_dtype':all(not v.dtype.hasobject for v in arrays.values())}
 failed,_=e.construct_rows(starts,terms,presence,{}, {'gap_free_duration_complete':False},freeze,hist)
 checks['incomplete_capture_not_promoted_to_primary']=not any(r['duration_mask'] for r in failed)
 start_sequences={s['sequence']:s for s in starts.values()}
 v.verify_id_memberships(arrays,start_sequences,freeze,hist)
 checks['independent_identity_and_membership_verification']=True
 for key in ('source_id','request_group_id','execution_id','historical_train_group_overlap','prefreeze_observer_group_overlap'):
  poisoned={k:a.copy() for k,a in arrays.items()}
  poisoned[key][0]=b'0'*64 if poisoned[key].dtype.kind=='S' else not bool(poisoned[key][0])
  try:v.verify_id_memberships(poisoned,start_sequences,freeze,hist)
  except AssertionError:checks['reject_poisoned_'+key]=True
  else:checks['reject_poisoned_'+key]=False
 opened=[]
 with tempfile.TemporaryDirectory(prefix='worker_replay_qualification_') as folder:
  p=Path(folder)/'history.npz';np.savez_compressed(p,train_indices=np.array([0]),development_indices=np.array([1]),request_group_id=np.array([e.sha(str(i).encode()) for i in range(4)],dtype='S64'),source_id=np.array([e.sha(('s'+str(i)).encode()) for i in range(4)],dtype='S64'),retrospective_test_indices=np.array([2,3]),duration_ms=np.array([1.,2.,999999.,888888.]),metadata_json=np.asarray('HELD_OUT_SENTINEL'))
  original=zipfile.ZipFile.open
  def locked_open(self,name,*args,**kwargs):
   assert name in ('train_indices.npy','development_indices.npy','request_group_id.npy','source_id.npy');opened.append(name);return original(self,name,*args,**kwargs)
  with patch.object(zipfile.ZipFile,'open',locked_open):sets,read_audit=e.historical_sets({'historical_overlap':{'source_npz':str(p),'sha256':e.sha_file(p)}})
  checks['historical_reader_opens_no_test_or_target_members']=len(opened)==6 and all(x in ('train_indices.npy','development_indices.npy','request_group_id.npy','source_id.npy') for x in opened)
  checks['historical_selected_rows_only']=len(sets['train_request_group_id'])==len(sets['development_request_group_id'])==1
  opened.clear()
  with patch.object(zipfile.ZipFile,'open',locked_open):verified_sets,verified_read_audit=v.history_memberships({'historical_overlap':{'source_npz':str(p),'sha256':e.sha_file(p)}})
  checks['independent_historical_reader_only_train_dev_metadata']=verified_sets==sets and len(opened)==6
 assert all(checks.values()),checks
 result={'passed':True,'scope':'synthetic qualification only, no real future outcomes read','checks':{k:bool(v) for k,v in checks.items()},'exporter_sha256':e.sha_file(e.__file__),'verification_script_sha256':e.sha_file(v.__file__),'qualification_script_sha256':e.sha_file(__file__),'old_worker_test_accessed':False,'gpu_used':False}
 p=Path(__file__).with_name('WORKER_PROSPECTIVE_REPLAY_SYNTHETIC_QUALIFICATION.json');p.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))

if __name__=='__main__':main()
