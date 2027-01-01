"""Complete failed copy-only preparation by verifying existing identical bytes."""
from pathlib import Path
import collections,hashlib,json,os,sys,time
ROOT=Path('/home/qian-qi/wsp0b80-ownc-head196-continuation-v3')
OLD=Path('/tmp/wsp0b80-ownc-head196-rog-v2')
REC=Path('/home/qian-qi/wsp0b80-ownc-head196-v2-failed-recovery-20261221')
V2='63660e7e2d6db0ebe8c381090abec90f758e880d968cb8b5c82753d1ef768817'
def need(c,m):
 if not c:raise RuntimeError(m)
def jb(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def read(p,sha=None):
 need(p.is_file() and not p.is_symlink(),'ordinary input '+str(p));b=p.read_bytes()
 if sha is not None:need(pin(b)['sha256']==sha,'input identity '+str(p))
 return b
WRITE_STATS=dict(existing_files_verified=0,new_files_written=0,new_bytes_written=0)
def save(name,b):
 p=ROOT/name;p.parent.mkdir(parents=True,exist_ok=True)
 if p.exists():
  need(not p.is_symlink() and p.read_bytes()==b,'existing prepared bytes '+name);WRITE_STATS['existing_files_verified']+=1;return pin(b)
 WRITE_STATS['new_files_written']+=1;WRITE_STATS['new_bytes_written']+=len(b)
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(b)
def main():
 cpu=time.process_time();start=time.monotonic()
 need(ROOT.is_dir() and not ROOT.is_symlink() and str(Path(__file__).resolve().parent)==str(ROOT),'owned home source root')
 need(all(not (ROOT/n).exists() for n in ('applied','evaluation','execution','INPUT_MANIFEST.json','PROTOCOL.json')),'complete only unexecuted preparation')
 fs=os.statvfs(ROOT);need(fs.f_bavail*fs.f_frsize>=10*1024**3 and fs.f_favail>=50000,'home storage preflight')
 need(os.stat(ROOT).st_dev!=os.stat('/tmp').st_dev,'distinct home filesystem')
 old_manifest_raw=read(OLD/'INPUT_MANIFEST.json','5c2f36ae4f025fc0452bced297530a41eaabe64d28dab9a29e7875073c7213db')
 m=json.loads(old_manifest_raw);old_inputs=m['inputs'];all_inputs={};origins={}
 snapshot_raw=read(REC/'FAILURE_SNAPSHOT.json','96c7f8789610507dce08eda5b16233f182b3e1f60233ce721a821acffd8ff2de')
 snapshot=json.loads(snapshot_raw);inventory=json.loads(read(REC/'ALL_SAVED_SCIENTIFIC_FILES.json','6cc7a682a19de80860eab2b01124dfe3d3fd433c20f3707cc5483260f15483aa'))
 old_protocol_raw=read(OLD/'PROTOCOL.json',V2);old_protocol=json.loads(old_protocol_raw)
 need(snapshot['complete_application_case_count']==301 and snapshot['saved_complete_application_states']==132478,'fixed complete prefix')
 need(not snapshot['evaluation_directory_exists'] and not snapshot['complete_action_seal_exists'],'old incomplete event')
 fit_m_raw=read(OLD/'fit/OUTPUT_MANIFEST.json','e1bf1cbdc7c7bab65d96dca98624d711ffad0d3d7ca1f7be088d110064a6797e')
 fit_manifest=json.loads(fit_m_raw);need(len(fit_manifest)==958,'complete original fit')
 seal_raw=read(OLD/'fit/SEALED_PARAMETERS.json','6b5bdd12dec92c9bec8534f46bcd162752eacc490dbcaf3852fdf71ede68671f')
 seal=json.loads(seal_raw);need(seal['source_protocol_sha256']==V2,'old fit source protocol')
 def copy_input(old,name,identity):
  b=read(old);need(pin(b)==identity,'copy pinned input');all_inputs[name]=save(name,b);origins[name]=dict(original_path=str(old),**identity)
 for name,identity in old_inputs.items():copy_input(OLD/name,name,identity)
 for item in fit_manifest:
  identity={k:item[k] for k in ('bytes','sha256')};copy_input(OLD/'fit'/item['name'],'fit/'+item['name'],identity)
 copy_input(OLD/'fit/OUTPUT_MANIFEST.json','fit/OUTPUT_MANIFEST.json',pin(fit_m_raw))
 cases={c['output_name']:c for c in m['cases']};reuse={}
 for entry in snapshot['saved_complete_application_cases']:
  name=entry['output_name'];case=cases[name];old_prefix='applied/'+name+'/';files={}
  expected={name+'/E6_BASELINE_ACTIONS.u8',name+'/HEAD_SUMMARY.json'}
  for arm in seal['candidates']:expected|={name+'/'+arm+'_TAIL8.f64le.gz',name+'/'+arm+'_ACTIONS.u8'}
  if not case['fit']:expected|={name+'/H48.f64le.gz',name+'/OUT0_4.f64le.gz',name+'/TARGET4.f64le.gz'}
  observed={n.removeprefix('applied/') for n in inventory if n.startswith(old_prefix)}
  need(observed==expected,'exact complete original block inventory '+name)
  for relative in sorted(expected):
   identity=inventory['applied/'+relative];target='reuse/'+relative
   copy_input(OLD/'applied'/relative,target,identity);files[relative]=dict(input=target,**identity)
  row=json.loads(read(ROOT/'reuse'/name/'HEAD_SUMMARY.json'))
  need(row['output_name']==name and row['states']==case['states'] and row['ordinal']==case['ordinal'],'case metadata binding')
  need(all(row['arms'][a]['parameters']==seal['candidates'][a]['parameters'] and row['arms'][a]['actual_head_forwards']==case['states'] for a in seal['candidates']),'candidate and completed-call binding')
  reuse[name]=dict(states=case['states'],group=case['group'],files=files,original_summary=entry['summary'],old_parent_control_completion_inferred_from_frozen_source=True)
 remaining=[c for c in m['cases'] if c['output_name'] not in reuse]
 need([(c['output_name'],c['states']) for c in remaining]==[('confirmation_060',295),('confirmation_061',672),('confirmation_062',173),('confirmation_063',593)],'fixed four unfinished worlds')
 need(sum(c['states'] for c in remaining)==1733 and all(not c['fit'] for c in remaining),'four audit-only worlds')
 reuse_record=dict(schema='hepta.own-c-head196.reuse-complete-blocks.v3',original_protocol=V2,original_job='1a29ac319f9-d253-652a',
  old_event_status='failed',old_terminal_profile_available=False,old_exact_total_CPU_available=False,cases=reuse,
  complete_worlds=301,complete_states=132478,remaining_worlds=[dict(name=c['output_name'],states=c['states']) for c in remaining],
  original_partial_world=dict(name='confirmation_060',states=295,complete_saved_candidate_TAILs=4,candidate_head_forward_lower_bound=1180),
  current_event_recomputes_all_four_worlds=True,new_fit_or_candidate_selection=False)
 all_inputs['REUSE_MANIFEST.json']=save('REUSE_MANIFEST.json',jb(reuse_record))
 binding=dict(original_protocol_sha256=V2,parameters_seal=pin(seal_raw),fit_manifest=pin(fit_m_raw),
  fit_result=inventory['fit/RESULT.json'],original_input_manifest=pin(old_manifest_raw),recovery_snapshot=pin(snapshot_raw),
  original_observed_candidate_head_forward_lower_bound=928526,new_candidate_head_forwards=12131,
  minimum_repeated_candidate_head_forwards=1180,new_hidden_rows=1733,minimum_repeated_hidden_rows=295,
  new_cached_parent_controls=1733,minimum_repeated_parent_controls=295,no_new_fit=True)
 all_inputs['CONTINUATION_BINDING.json']=save('CONTINUATION_BINDING.json',jb(binding))
 save('EVALUATION_DECLARED_INPUTS.json',read(OLD/'EVALUATION_DECLARED_INPUTS.json','d91124774eaf4749953d270de64bc32171d7d82c523bfc05d8ff39ebf2f4192a'))
 save('provenance/ORIGINAL_V2_PROTOCOL.json',old_protocol_raw);save('provenance/ORIGINAL_INPUT_MANIFEST.json',old_manifest_raw)
 save('provenance/FAILURE_SNAPSHOT.json',snapshot_raw);save('provenance/ALL_SAVED_SCIENTIFIC_FILES.json',read(REC/'ALL_SAVED_SCIENTIFIC_FILES.json'))
 save('provenance/ORIGINAL_H_DURABLE_STATUS.json',read(REC/'H_DURABLE_STATUS.json'))
 for name in ('checked_replay.py','legacy_task.py','joint_task.py','joint_deploy.py'):
  b=read(OLD/'pinned'/name);need(pin(b)==old_protocol['source_files']['pinned/'+name],'pinned old arithmetic source');save('pinned/'+name,b)
 m.update(schema='hepta.own-c-head196.continuation-inputs.v3',inputs=all_inputs,apply_inputs=all_inputs.copy(),fit_inputs={},
  fit_stage_execution_authorized=False,historical_fit_fields_retained_as_lineage=True,continuation_reused_worlds=301,continuation_new_application_worlds=4)
 manifest_pin=save('INPUT_MANIFEST.json',jb(m));save('COPIED_INPUT_ORIGINS.json',jb(origins))
 receipt=dict(preparation_sequence_includes_failed_copy_job='1a29ad348b9-d253-6643',this_completion_writes=dict(WRITE_STATS),input_manifest=manifest_pin,copied_input_files=len(all_inputs),copied_input_bytes=sum(p['bytes'] for p in all_inputs.values()),
  old_fit_output_files=959,reused_application_files=sum(len(x['files']) for x in reuse.values()),reused_worlds=301,reused_states=132478,
  new_application_worlds=4,new_application_states=1733,new_hidden_or_head_execution=0,new_fitting=0,new_DP=0,independent_evaluation_payload_reads=0,
  CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start,home_free_bytes=os.statvfs(ROOT).f_bavail*os.statvfs(ROOT).f_frsize,home_free_inodes=os.statvfs(ROOT).f_favail)
 save('PREPARATION_RECEIPT.json',jb(receipt));need('numpy' not in sys.modules,'no scientific import')
 print(json.dumps(receipt),flush=True)
if __name__=='__main__':main()
