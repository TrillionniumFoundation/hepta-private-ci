from pathlib import Path
import json,hashlib,os,stat,sys,time,datetime,subprocess
ROOT=Path('/home/alex/.local/state/heptatrader/neuron-learning/laya-resident-reset-1791349390533')
PARENT=Path('/home/alex/.local/state/heptatrader/neuron-learning/laya-candidates/resume-real-v3')
CHILD=ROOT/'candidates/c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286/artifact'
RUNTIME=Path('/home/alex/.local/share/heptatrader/laya-resident/releases/08082d837b9c3d27ed2dc8dd1c87250536880120abec26a9861f983e7c08e223')
BASE=Path('/home/alex/.local/share/heptatrader/laya-runtime/base/e4e9ddf21a7b1903b7acffd8814ad4307bf63a67/model.safetensors')
PINS={"learn/laya_cell/model.py":"64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d","learn/laya_cell/resident_model.py":"5d4c0dc65fd5b765f4f01e949220854a352ef5cb2e984e5551d2470ec4f34cdb","learn/laya_cell/resident_predict.py":"5aeaf0649edc3e9064b94e250c52962a6b19cc36518365230ac58135e5bf88c7","learn/laya_cell/resident_price_calibration.py":"e4a83db996d36c5079691c6dc273de8097f58264f8b1b6c7f1361f49fa421bf1","learn/laya_cell/resident_price_calibration_v3.py":"623e2e871644d6f68efaba91e331150da0a453b557155aec4665b21b28dd0a96","learn/laya_cell/resident_parent_calibration.py":"b8de3e60747aa8dea0fe7e0f9b90f33b34b49e399efa700a1b45f1ad83f08566","learn/laya_cell/resident_action_v2_research.py":"57107c7d5ba3eb72dd20ca7985a454f7c70b9c57dcfe417454fa49396edd5674","learn/laya_cell/dataset.py":"bdc75bbfbe2b6d6ff674d36b86ddc5502f263cb5cca7ba3f01fb9cb878fea22b","learn/laya_cell/resident_price_input.py":"6f0f08807f00270da381e7fbc0add6f48d19636528de23382556e2c58f396d62"}
def version(s):return ':'.join(map(str,(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)))
reads=[]
def pinned(path,cap,expected=None):
 before=path.stat()
 if not stat.S_ISREG(before.st_mode) or before.st_size>cap:raise ValueError('BOUNDED_REGULAR_METADATA_OR_SOURCE')
 b=path.read_bytes();after=path.stat()
 if version(before)!=version(after):raise ValueError('READ_CHANGED')
 d={'path':str(path),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'version':version(after),'mtime_ns':after.st_mtime_ns}
 if expected is not None:d.update(expected_sha256=expected,matches_frozen=d['sha256']==expected)
 reads.append(d);return b,d
sb,sp=pinned(ROOT/'control/status.json',65536);status=json.loads(sb)
out={'schema':'hepta.pocket-current-metadata-snapshot.v4','utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
 'status_identity':sp,'status':{},'candidate_metadata':{},'opaque_adapter_checks':[],'runtime_source_checks':[],
 'no_atomic_multi_file_snapshot_claim':True,'model_imports':0,'model_forwards':0,'label_or_logit_rows_read':0,
 'base_file_bytes_read':0,'small_adapter_bytes_hashed_only':0,'lease_acquires':0,'orders':0}
for k in ('at_ms','state','job_counts','last_candidate_id','automatic_promotion','automatic_trading','canonical_agentd_owner_connected',
 'broker_orders_sent','pending_evaluations','pending_original_trials','viable_pending_evaluations','evaluation_queue_checked_at_ms',
 'mature_rows','new_mature_rows','training_cadence_seconds','current_blockers_checked_at_ms','current_blockers'):
 v=status.get(k)
 if isinstance(v,(str,int,float,bool,type(None),dict)):out['status'][k]=v
 elif isinstance(v,list):out['status'][k]={'count':len(v),'items_not_copied':True}
for key in ('latest_candidate_registration','training_lineage'):
 d=status.get(key);out[key]={'keys':sorted(d) if isinstance(d,dict) else None}
 if isinstance(d,dict):
  out[key]['selected']={k:d[k] for k in ('candidate_id','job_id','parent_id','training_state','registration_state','state','at_ms',
   'configured_training_parent','initial_parent_directory','mode','completed_jobs_are_cumulative_updates','optimizer_reset_each_job',
   'optimizer_reset_between_epochs','config_path','source_config_path','reason') if k in d}
for role,path,want in (('parent',PARENT/'candidate.json','e95792264cb554d8d091d6d8e6ef65d68b293f8df2a9c29cb418e2251273f904'),('child',CHILD/'candidate.json','4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9')):
 b,d=pinned(path,1048576,want);j=json.loads(b)
 item={'identity':d,'candidate_id':j.get('candidate_id'),'parent_id':j.get('parent_id'),'adapter_sha256':j.get('adapter_sha256'),
  'price_output_profile':j.get('price_output_profile'),'action_output_profile':j.get('action_output_profile'),
  'action_head_trained':j.get('action_head_trained'),'profile_parameter_keys':sorted(j.get('profile',{}))}
 for k in ('price_calibration','action_training_profile','parent_calibration_comparator'):
  v=j.get(k);item[k]={'present':isinstance(v,dict)}
  if isinstance(v,dict):
   item[k].update(profile_id=v.get('profile_id'),adapter_sha256=v.get('adapter_sha256'))
   if isinstance(v.get('calibration'),dict):item[k]['nested_calibration_profile_id']=v['calibration'].get('profile_id')
 out['candidate_metadata'][role]=item
for role,path,want in (('parent',PARENT/'adapter.safetensors','52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73'),('child',CHILD/'adapter.safetensors','94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0')):
 b,d=pinned(path,65536,want);out['small_adapter_bytes_hashed_only']+=len(b);out['opaque_adapter_checks'].append({'role':role,**d,'tensor_values_decoded':False})
for name,want in PINS.items():
 b,d=pinned(RUNTIME/name,131072,want);out['runtime_source_checks'].append(d)
s=BASE.stat();out['base_stat_only']={'path':str(BASE),'bytes':s.st_size,'version':version(s),
 'historical_sha256':'9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204',
 'current_sha256_not_recomputed':True,'matches_previous_stat_version':version(s)=='66306:33440709:643835514:1791333288314559557:1798078186358290384'}
artifact_stats=[]
for p in (ROOT/'candidates').iterdir():
 f=p/'artifact/candidate.json'
 if f.is_file():
  s=f.stat();artifact_stats.append({'job_directory':p.name,'bytes':s.st_size,'mtime_ns':s.st_mtime_ns,'version':version(s)})
if len(artifact_stats)>512:raise ValueError('CANDIDATE_STAT_CAP')
out['latest_candidate_files_by_mtime']=sorted(artifact_stats,key=lambda x:x['mtime_ns'],reverse=True)[:3]
out['candidate_files_statted']=len(artifact_stats)
out['runtime_and_config_pointer_metadata']={}
for directory in (RUNTIME.parent.parent,Path('/home/alex/.config/heptatrader-laya-resident')):
 if directory.is_dir():
  names=sorted(p.name for p in directory.iterdir())
  out['runtime_and_config_pointer_metadata'][str(directory)]={'entry_count':len(names),'pointer_entries':{}}
  for name in ('current','CURRENT','current.json','active.json','latest','LATEST'):
   p=directory/name
   if os.path.lexists(p):
    s=p.lstat();v={'bytes':s.st_size,'mtime_ns':s.st_mtime_ns,'symlink':p.is_symlink()}
    if p.is_symlink():v['target']=os.readlink(p)
    elif p.is_file() and s.st_size<=4096:
     b,d=pinned(p,4096);v['identity']=d
     try:
      j=json.loads(b);v['keys']=sorted(j) if isinstance(j,dict) else None
      if isinstance(j,dict):v['selected']={k:j[k] for k in ('config_path','runtime_directory','candidate_id','parent_directory','state') if k in j}
     except Exception:v['content_not_emitted']=True
    out['runtime_and_config_pointer_metadata'][str(directory)]['pointer_entries'][name]=v
out['evaluation_or_saved_logits_files_read']=0;out.pop('label_or_logit_rows_read')
out['candidate_metadata_selected_fields_only_emitted']=True
try:
 proc=subprocess.run(['/usr/bin/systemctl','--user','list-units','--all','--type=service','--no-legend','--no-pager','--plain','heptatrader*laya*'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=5)
 if len(proc.stdout)>16384 or len(proc.stderr)>4096:raise ValueError('SYSTEMD_OUTPUT_CAP')
 units=[]
 for line in proc.stdout.splitlines():
  fields=line.split()
  if len(fields)>=4 and fields[0].endswith('.service'):units.append({'unit':fields[0],'load':fields[1],'active':fields[2],'sub':fields[3]})
 out['systemd_laya_services']={'returncode':proc.returncode,'units':units,'stderr_present':bool(proc.stderr),'stderr_sha256':hashlib.sha256(proc.stderr.encode()).hexdigest()}
except Exception as exc:out['systemd_laya_services']={'error_type':type(exc).__name__,'service_activity_unknown':True}
mem=Path('/proc/meminfo').read_text();psi=Path('/proc/pressure/memory').read_text()
out['resources']={'mem_available_bytes':int(next(x.split()[1] for x in mem.splitlines() if x.startswith('MemAvailable:')))*1024,'memory_PSI':psi,'worker_admission_performed':False}
endb,endp=pinned(ROOT/'control/status.json',65536);end=json.loads(endb)
out['ending_status_identity']=endp;out['status_file_changed_during_snapshot']=sp['sha256']!=endp['sha256']
out['ending_status']={k:end.get(k) for k in ('at_ms','state','job_counts','last_candidate_id','viable_pending_evaluations','canonical_agentd_owner_connected','automatic_trading')}
frozen_id='8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a'
out['latest_registered_candidate_matches_frozen']=status.get('last_candidate_id')==end.get('last_candidate_id')==frozen_id
out['new_registered_candidate_detected']=status.get('last_candidate_id')!=frozen_id or end.get('last_candidate_id')!=frozen_id
out['canonical_live_serving_identity_claimed']=False
out['all_opened_file_identities']=reads
print(json.dumps(out,sort_keys=True))
