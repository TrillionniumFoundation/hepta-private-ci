"""Fixed-protocol offline prospective replay export; never fits a model."""
from pathlib import Path
import argparse,collections,hashlib,json,math,os,re,time,zipfile
import numpy as np

PROTOCOL_SHA='d644659cbff07546a43ee21eeebee605734f0810d0b58de89894be1551d1727f'
CLASSES=('python','shell','build_tool','repository_tool','filesystem_inspection','system_tool','other_language_runtime','hepta_binary')
HEX=re.compile(r'^[0-9a-f]{64}$')
ROOT=Path('/home/alex/hcsn_stem49878/worker_observer_v1/replay_20261227_v1')

def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def sha_file(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for chunk in iter(lambda:f.read(1048576),b''):h.update(chunk)
 return h.hexdigest()
def write_json(p,obj):
 with p.open('x') as f:json.dump(obj,f,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())

def npy_header(f):
 v=np.lib.format.read_magic(f)
 if v==(1,0):shape,fortran,dtype=np.lib.format.read_array_header_1_0(f)
 elif v==(2,0):shape,fortran,dtype=np.lib.format.read_array_header_2_0(f)
 else:raise ValueError('unsupported array header')
 assert not fortran and not dtype.hasobject
 return shape,dtype

def selected_ids(z,name,ids=None):
 assert name in ('train_indices','development_indices','request_group_id','source_id')
 with z.open(name+'.npy') as f:
  shape,dtype=npy_header(f);assert len(shape)==1
  if ids is None:
   assert name in ('train_indices','development_indices')
   return np.frombuffer(f.read(shape[0]*dtype.itemsize),dtype=dtype).copy()
  assert name in ('request_group_id','source_id')
  ids=np.asarray(ids,np.int64);assert len(ids) and np.all(ids[1:]>ids[:-1]) and ids[0]>=0 and ids[-1]<shape[0]
  begin=f.tell();out=np.empty(len(ids),dtype=dtype);edges=np.r_[0,np.flatnonzero(np.diff(ids)!=1)+1,len(ids)]
  for a,b in zip(edges[:-1],edges[1:]):
   f.seek(begin+int(ids[a])*dtype.itemsize);raw=f.read(int(b-a)*dtype.itemsize);assert len(raw)==int(b-a)*dtype.itemsize
   out[a:b]=np.frombuffer(raw,dtype=dtype)
 return out

def historical_sets(protocol):
 h=protocol['historical_overlap'];p=Path(h['source_npz']);assert sha_file(p)==h['sha256'];out={};audit=[]
 with zipfile.ZipFile(p) as z:
  for part in ('train','development'):
   ids=selected_ids(z,part+'_indices');audit.append({'array':part+'_indices','rows':len(ids)})
   for key in ('request_group_id','source_id'):
    values=selected_ids(z,key,ids).astype(str);assert all(HEX.fullmatch(x) for x in values)
    out[part+'_'+key]=set(values.tolist());audit.append({'array':key,'selected_partition':part,'rows':len(ids)})
 return out,audit

def load_final_capture(protocol,freeze):
 capture=Path(protocol['capture_dir']);summary=json.loads((capture/'summary.json').read_text());path=capture/'events.jsonl'
 assert summary['source_kind']=='prospective_worker_metadata' and summary['observer_script_sha256']==protocol['collector_sha256']
 starts={};terms={};presence={};quarantine={};counts=collections.Counter();chain='0'*64;last_mono=-1;h=hashlib.sha256();prefix=hashlib.sha256();total_bytes=0;last=None;first=None
 with path.open('rb') as f:
  for number,line in enumerate(f,1):
   assert len(line)<=1048576 and line.endswith(b'\n');r=json.loads(line);rhash=r.pop('record_sha256')
   assert r['sequence']==number and r['previous_record_sha256']==chain and sha(canonical(r))==rhash
   assert r['observer_monotonic_ns']>=last_mono or r['event']=='coverage_end'
   last_mono=r['observer_monotonic_ns'];chain=rhash;r['record_sha256']=rhash;h.update(line);total_bytes+=len(line)
   if total_bytes<=freeze['prefix_complete_bytes']:prefix.update(line)
   counts[r['event']]+=1
   if first is None:first=r;assert r['event']=='coverage_start'
   if r['event']=='start_observed':
    assert r['model_prediction_made'] is False and r['job_id'] not in starts
    assert r['execution_id']==sha(canonical(['pocket4',r['job_id'],r['launch_nonce']]))
    starts[r['job_id']]=r
   elif r['event']=='terminal_observed':assert r['job_id'] not in terms;terms[r['job_id']]=r
   elif r['event']=='terminal_file_first_seen':assert r['job_id'] not in presence;presence[r['job_id']]=r
   elif r['event']=='job_quarantined':quarantine[r['job_id']]=r
   last=r
 assert first and last['event']=='coverage_end'
 assert total_bytes==summary['events_bytes'] and h.hexdigest()==summary['events_sha256'] and chain==summary['final_chain_sha256']
 assert prefix.hexdigest()==freeze['prefix_complete_sha256'] and sum(counts.values())==summary['event_records']
 assert summary['models_run']==summary['actual_predictions_made']==0
 return starts,terms,presence,quarantine,summary,dict(counts)

def raw_features(start):
 x=np.zeros(16,np.float64);mask=np.ones(16,bool);valid=True;reason=[];kind=start['executable_class']
 if kind in CLASSES:x[CLASSES.index(kind)]=1.
 else:valid=False;reason.append('unsupported_executable_class');mask[:8]=False
 limits=((1,604800),(1,1000),(16777216,2**63-1),(0,19))
 for k,(name,(lo,hi)) in enumerate(zip(('timeout_seconds','cpu_quota_percent','memory_max_bytes','nice'),limits)):
  value=start['request_resources'].get(name);present=type(value)==int
  assert start['resource_field_available'].get(name)==present
  x[12+k]=int(present);mask[8+k]=present
  if present:
   x[8+k]=value
   if not lo<=value<=hi or int(float(value))!=value:valid=False;reason.append('invalid_or_inexact_'+name)
 fixed=x.copy();fixed[8]=math.log1p(x[8]) if x[8]>=0 else np.nan;fixed[9]/=100.;fixed[10]=math.log1p(x[10]/1048576.) if x[10]>=0 else np.nan;fixed[11]/=19.
 return x,mask,fixed.astype(np.float32),valid,reason

def construct_rows(starts,terms,presence,quarantine,summary,freeze,history):
 cutoff=freeze['observer_sequence_exclusive_cutoff'];mono=freeze['freeze_monotonic_ns']
 is_future=lambda s:s['sequence']>cutoff and s['observer_monotonic_ns']>mono
 group_id=lambda s:sha(('pocket4:'+s['request_group_id']).encode()) if isinstance(s.get('request_group_id'),str) and HEX.fullmatch(s['request_group_id']) else None
 past_groups={group_id(s) for s in starts.values() if not is_future(s)}-{None}
 chosen=sorted((s for s in starts.values() if is_future(s)),key=lambda s:s['sequence'])
 assert len({s['execution_id'] for s in chosen})==len(chosen)
 result=[];invalid_counts=collections.Counter()
 for s in chosen:
  x,mask,fixed,valid,reasons=raw_features(s);gid=group_id(s);source=sha(('pocket4:'+s['job_id']).encode());end=terms.get(s['job_id']);first=presence.get(s['job_id'])
  train_overlap=gid in history['train_request_group_id'];dev_overlap=gid in history['development_request_group_id'];past_overlap=gid in past_groups
  physical_overlap=source in history['train_source_id'] or source in history['development_source_id']
  measured=False;duration=np.nan;nonzero=-1;disposition='label_not_observed_by_horizon'
  if s['job_id'] in quarantine:disposition='job_quarantined_unknown'
  if end is not None:
   assert end['launch_nonce']==s['launch_nonce'] and end['model_prediction_made'] is False
   assert end['start_observation_sequence']==s['sequence'] and first and end['first_terminal_presence_sequence']==first['sequence']
   assert end['sequence']>s['sequence'] and end['observer_monotonic_ns']>=s['observer_monotonic_ns']
   disposition=end['disposition']
   if end['normal_supervised_target_eligible']:
    assert s['predictable_episode_candidate'] and s['sequence']<first['sequence']<end['sequence']
    assert s['observer_monotonic_ns']<=first['observer_monotonic_ns']<=end['observer_monotonic_ns']
   if disposition in ('normal_zero_exit','normal_nonzero_exit'):
    flags=end['terminal_flags'];code=end['observed_exit_code'];a=s['producer_start_unix_ms'];b=end['producer_terminal_unix_ms']
    assert type(code)==int and code>=0 and type(a)==int and type(b)==int and b>=a
    assert flags['output_complete'] is True and flags['output_durable'] is True
    assert flags['timed_out'] is not True and flags['cancelled'] is not True and flags['status_authoritative'] is not False and not flags['effect_outcome_unknown']
    assert end['normal_supervisor_elapsed_ms']==b-a and end['normal_exit_nonzero']==int(code!=0)
    assert disposition==('normal_zero_exit' if code==0 else 'normal_nonzero_exit')
    duration=float(b-a);nonzero=int(code!=0);measured=s['job_id'] not in quarantine
   else:assert end['normal_supervisor_elapsed_ms'] is None and end['normal_exit_nonzero'] is None and not end['normal_supervised_target_eligible']
  if gid is None:valid=False;reasons.append('missing_group_digest')
  for reason in reasons:invalid_counts[reason]+=1
  candidate=bool(s['predictable_episode_candidate'])
  primary=bool(candidate and valid and measured and not physical_overlap and summary['gap_free_duration_complete'] and end and end['normal_supervised_target_eligible'])
  novel=primary and not(train_overlap or dev_overlap or past_overlap)
  result.append({'features_raw':x,'feature_mask':mask,'features_fixed':fixed,'source_id':source,'execution_id':s['execution_id'],'request_group_id':gid or '',
   'duration_ms':duration if measured else np.nan,'log_duration':math.log1p(duration/1000.) if measured else np.nan,'exit_nonzero':nonzero if measured else -1,
   'measurement_mask':measured,'duration_mask':primary,'exit_nonzero_mask':primary,'new_group_mask':novel,'input_valid':valid,'observer_candidate':candidate,
   'historical_train_group_overlap':train_overlap,'historical_development_group_overlap':dev_overlap,'prefreeze_observer_group_overlap':past_overlap,'historical_train_or_development_execution_overlap':physical_overlap,'historical_test_overlap':-1,
   'start_sequence':s['sequence'],'first_terminal_presence_sequence':first['sequence'] if first else -1,'label_sequence':end['sequence'] if end else -1,
   'start_observed_monotonic_ns':s['observer_monotonic_ns'],'label_observed_monotonic_ns':end['observer_monotonic_ns'] if end else -1,
   'start_observed_wall_unix_ns':s['observer_wall_unix_ns'],'label_observed_wall_unix_ns':end['observer_wall_unix_ns'] if end else -1,
   'producer_start_unix_ms':s['producer_start_unix_ms'] if type(s['producer_start_unix_ms'])==int else -1,'producer_terminal_unix_ms':end['producer_terminal_unix_ms'] if end and type(end['producer_terminal_unix_ms'])==int else -1,
   'source_start_record_sha256':s['record_sha256'],'source_terminal_record_sha256':end['record_sha256'] if end else '',
   'disposition':disposition,'timed_out':bool(end and end['terminal_flags']['timed_out'] is True),'cancelled':bool(end and end['terminal_flags']['cancelled'] is True)})
 return result,{'all_source_start_records':len(starts),'excluded_before_either_cutoff':len(starts)-len(chosen),'prefreeze_observer_request_groups':len(past_groups),'invalid_input_reasons':dict(invalid_counts)}

def array_pack(rows):
 n=len(rows);out={}
 for k,dtype in [('features_raw',np.float64),('features_fixed',np.float32),('feature_mask',np.bool_)]:out[k]=np.asarray([r[k] for r in rows],dtype=dtype).reshape(n,16)
 for k in ('duration_ms','log_duration'):out[k]=np.asarray([r[k] for r in rows],np.float64)
 for k in ('exit_nonzero','historical_test_overlap'):out[k]=np.asarray([r[k] for r in rows],np.int8)
 for k in ('measurement_mask','duration_mask','exit_nonzero_mask','new_group_mask','input_valid','observer_candidate','historical_train_group_overlap','historical_development_group_overlap','prefreeze_observer_group_overlap','historical_train_or_development_execution_overlap','timed_out','cancelled'):out[k]=np.asarray([r[k] for r in rows],np.bool_)
 for k in ('start_sequence','first_terminal_presence_sequence','label_sequence','start_observed_monotonic_ns','label_observed_monotonic_ns','start_observed_wall_unix_ns','label_observed_wall_unix_ns','producer_start_unix_ms','producer_terminal_unix_ms'):out[k]=np.asarray([r[k] for r in rows],np.int64)
 for k in ('source_id','execution_id','request_group_id','source_start_record_sha256','source_terminal_record_sha256','disposition'):out[k]=np.asarray([r[k] for r in rows],dtype='S64')
 out['primary_indices']=np.flatnonzero(out['duration_mask']);out['new_group_indices']=np.flatnonzero(out['new_group_mask'])
 return out

def run(root,wait_seconds):
 raw=(root/'protocol.json').read_bytes();assert sha(raw)==PROTOCOL_SHA;protocol=json.loads(raw);freeze=json.loads((root/'freeze_receipt.json').read_text())
 assert freeze['protocol_sha256']==PROTOCOL_SHA and freeze['cutoff_after_protocol_durable_write'] and not freeze['observer_outcome_values_decoded_or_used']
 deadline=time.monotonic()+wait_seconds;final=Path(protocol['capture_dir'])/'summary.json'
 while not final.exists():
  if time.monotonic()>=deadline:raise TimeoutError('final capture summary not available; no partial export')
  time.sleep(min(5,max(0,deadline-time.monotonic())))
 starts,terms,presence,quarantine,summary,events=load_final_capture(protocol,freeze);history,history_audit=historical_sets(protocol)
 rows,audit=construct_rows(starts,terms,presence,quarantine,summary,freeze,history);arrays=array_pack(rows);n=len(rows);active=arrays['duration_mask'];novel=arrays['new_group_mask']
 assert np.all(arrays['start_sequence']>freeze['observer_sequence_exclusive_cutoff']) and np.all(arrays['start_observed_monotonic_ns']>freeze['freeze_monotonic_ns'])
 assert np.array_equal(active,arrays['exit_nonzero_mask']) and np.all(novel<=active)
 assert np.all(np.isfinite(arrays['duration_ms'][active])) and np.isin(arrays['exit_nonzero'][active],[0,1]).all()
 assert np.all(arrays['historical_test_overlap']==-1)
 group_counts=collections.Counter(r['request_group_id'] for r in rows if r['duration_mask'])
 manifest={'schema':'hepta.worker.prospective-replay-export.v1','protocol_sha256':PROTOCOL_SHA,'freeze_receipt_sha256':sha_file(root/'freeze_receipt.json'),'source_capture_summary_sha256':sha_file(final),'source_events_sha256':summary['events_sha256'],'collector_sha256':protocol['collector_sha256'],'exporter_sha256':sha_file(__file__),'capture_gap_free_duration_complete':summary['gap_free_duration_complete'],'freeze_monotonic_ns':freeze['freeze_monotonic_ns'],'observer_sequence_exclusive_cutoff':freeze['observer_sequence_exclusive_cutoff'],'rows':n,'primary_labeled_executions':int(active.sum()),'primary_nonzero_exits':int(arrays['exit_nonzero'][active].sum()),'new_group_labeled_executions':int(novel.sum()),'new_group_nonzero_exits':int(arrays['exit_nonzero'][novel].sum()),'primary_unique_request_groups':len(group_counts),'primary_repeated_presentations_above_one_per_group':sum(group_counts.values())-len(group_counts),'dispositions':dict(collections.Counter(r['disposition'] for r in rows)),'input_valid_rows':int(arrays['input_valid'].sum()),'historical_overlap_counts':{k:int(arrays[k].sum()) for k in ('historical_train_group_overlap','historical_development_group_overlap','prefreeze_observer_group_overlap','historical_train_or_development_execution_overlap')},'historical_metadata_read_audit':history_audit,'old_worker_test_arrays_or_labels_accessed':False,'old_test_overlap':'unknown_not_inspected','audit':audit,'source_event_counts':events,'units':{'features_raw':protocol['input_schema']['columns'],'duration_ms':'supervisor wall elapsed milliseconds','log_duration':'log1p(duration_ms/1000)','exit_nonzero':'conditional qualified uncensored nonzero process exit'},'source_id_mapping':'sha256(pocket4:job_id), consistent with old v1; separate execution_id binds host/job/nonce','target_availability':'confirmed terminal observer sequence/time; no outcome in START input','weights_or_normalizers_fit':False,'model_predictions_made':0,'evaluation_kind':'offline prospective observation replay, not online or prelaunch decision','models_frozen_before_cutoff':protocol['models_frozen_before_cutoff'],'empty_cohort_policy':'unavailable, never relax cutoff/mask/group rules'}
 arrays['metadata_json']=np.asarray(json.dumps(manifest,sort_keys=True));path=root/'worker_prospective_replay_v1.npz'
 if path.exists():raise FileExistsError('export is immutable')
 with path.open('xb') as f:np.savez_compressed(f,**arrays);f.flush();os.fsync(f.fileno())
 manifest.update(dataset_path=str(path),dataset_bytes=path.stat().st_size,dataset_sha256=sha_file(path));write_json(root/'worker_prospective_replay_v1.manifest.json',manifest)
 print(json.dumps({'dataset_path':str(path),'dataset_sha256':manifest['dataset_sha256'],'rows':n,'primary_labeled_executions':int(active.sum()),'new_group_labeled_executions':int(novel.sum()),'capture_complete':summary['gap_free_duration_complete']}),flush=True)

if __name__=='__main__':
 os.umask(0o077);p=argparse.ArgumentParser();p.add_argument('--root',default=str(ROOT));p.add_argument('--wait-seconds',type=float,default=0);a=p.parse_args()
 if not 0<=a.wait_seconds<=3600:p.error('bounded wait required')
 run(Path(a.root),a.wait_seconds)
