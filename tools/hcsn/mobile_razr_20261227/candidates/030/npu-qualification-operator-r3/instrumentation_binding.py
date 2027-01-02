"""Bind paired numeric evidence to two complete ordinary-App JNI invocations.

This reads existing evidence only. It cannot launch any process or phone action.
"""
from pathlib import Path
import hashlib,json,re,stat

def need(v,s):
 if not v:raise ValueError(s)
def digest(b):return hashlib.sha256(b).hexdigest()
def decode(b):
 def pairs(items):
  r={}
  for k,v in items:need(k not in r,'duplicate JSON field');r[k]=v
  return r
 return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('nonfinite JSON')))
def read(p):
 p=Path(p);s=p.lstat();need(p.is_absolute() and p.resolve()==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1,'canonical original evidence file')
 b=p.read_bytes();t=p.lstat();need(len(b)==s.st_size and all(getattr(s,k)==getattr(t,k)for k in ['st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns']),'evidence changed');return b
def ref(p):
 b=read(p);return {'path':str(p),'bytes':len(b),'sha256':digest(b)}
def checked(pin):
 need(type(pin)is dict and set(pin)=={'path','bytes','sha256'} and ref(Path(pin['path']))==pin,'exact original evidence reference');return read(Path(pin['path']))

def bind(folder,mode,probe_sha):
 folder=Path(folder);outer=decode(read(folder/'RESULT.json'));inv=decode(read(folder/'INVOCATION.json'))
 need(outer['schema']=='hepta.numeric-instrumentation.phone-leg.v2' and outer['passed']is True
      and outer['native_cleanup_known']is True and outer['physical_census_qualified']is True
      and outer['production_configuration_unchanged']is True and outer['original_instrumentation_process_absent_after_native_cleanup']is True,'successful complete original phone leg required')
 need(outer['mode']==mode and outer['app_or_ui_input']is False and outer['physical_display_inputs']==0
      and outer['production_files_written']is False and outer['automatic_retry']is False
      and outer['process_exit_used_as_qnn_cleanup_proof']is False,'ordinary no-input/no-fallback leg scope')
 need('unknown_cleanup_latch'not in outer and outer['invocation']==ref(folder/'INVOCATION.json'),'original invocation binding')
 need(inv['schema']=='hepta.numeric.instrumentation-invocation.v1' and inv['android_user']==0
      and inv['component']=='org.trillionnium.hepta.npuqualification/org.trillionnium.hepta.npuqualification.NumericQualification'
      and inv['single_attempt']is True and inv['ordinary_hia_admission']is False,'standard independent instrumentation invocation')
 args=inv['args'];need(args['mode']==mode and args['expected_uid']=='10481' and args['self_sha256']==probe_sha,'original suite and probe identity')
 need(args.get('preflight_only','false')=='false','Java-only preflight cannot qualify numerics')
 need(all(re.fullmatch('[0-9a-f]{64}',args[k]) for k in ['self_sha256','target_apk_sha256','instrumentation_apk_sha256'])
      and re.fullmatch('[0-9a-f]{32}',args['nonce']),'exact invocation hashes and nonce')
 expected=['am','instrument','--user','0','-w','-r']
 for k in ['mode','native_dir','dsp_dir','fixture','phone_reference','deadline_boottime_ns','nonce','self_sha256','output_dir','expected_uid','events_per_case','target_apk_sha256','instrumentation_apk_sha256']:
  expected+=['-e',k,args[k]]
 if 'preflight_only'in args:expected+=['-e','preflight_only','false']
 expected.append(inv['component']);need(inv['command_argv']==expected,'original exact ordinary instrument argv')
 recovery=decode(checked(outer['accessibility_recovery']))
 need(recovery['passed'] is True and recovery['actual_bound_service_verified'] is True and recovery['original_components_restored'] is True,'actual service binding restored after test')
 evidence=folder/'evidence';names={'RESULT.json','RECEIPTS.jsonl','NUMERIC.f64','INSTRUMENTATION.json','NATIVE.log'}
 pins={Path(p['path']).name:p for p in outer['evidence_files']};need(len(outer['evidence_files'])==5 and set(pins)==names,'complete five-file evidence')
 for name,p in pins.items():need(p['path']==str(evidence/name) and p==ref(evidence/name),'actual final evidence bytes')
 native_raw=read(evidence/'RESULT.json');native=decode(native_raw);wrapper=decode(read(evidence/'INSTRUMENTATION.json'))
 need(native==outer['native_result'] and wrapper==outer['instrumentation_wrapper'] and wrapper['native_result']==native
      and wrapper['native_result_sha256']==digest(native_raw),'native/wrapper/outer records must match')
 need(wrapper.get('same_owner_cleanup_known') is True,'original worker observed native cleanup')
 need(wrapper['schema']=='hepta.numeric.instrumentation-wrapper.v1' and wrapper['passed']is True
      and wrapper['native_return_code']==0 and native['passed']is True and native['cleanup_known']is True,'real successful native return and release required')
 for k in ['mode','nonce','self_sha256']:
  need(wrapper[k]==native[k]==args[k],'same JNI identity: '+k)
 for k in ['target_apk_sha256','instrumentation_apk_sha256']:need(wrapper[k]==args[k],'same installed artifact: '+k)
 need(native['invocation']=='android-instrumentation-jni' and native['self_kind']=='mapped_shared_object'
      and native['self_binding_verified']is True and native['boot_id']==inv['phone_boot'],'actual mapped numeric DSO')
 need(native['uid']==wrapper['uid']==10481 and native['pid']==wrapper['pid'] and native['tid']==wrapper['tid']
      and native['pid']!=native['tid'] and wrapper['process']=='org.trillionnium.hepta.local'
      and re.fullmatch(r'u:r:untrusted_app(?:_[^:]*)?:[^\r\n]+',native['selinux'])is not None,'ordinary App worker identity and domain')
 deadline=int(args['deadline_boottime_ns']);need(native['deadline_boottime_ns']==wrapper['deadline_boottime_ns']==outer['original_deadline_boottime_ns']==deadline,'same original deadline')
 need(inv['observed_device_boottime_ns']<=wrapper['started_boottime_ns']<=native['started_boottime_ns']<=native['finished_boottime_ns']<=wrapper['native_returned_boottime_ns']<=wrapper['finished_boottime_ns']<deadline,'original elapsed boottime order')
 for k in ['app_or_ui_input','ordinary_hia_admission','business_state_committed','namespace_or_selinux_policy_changed']:
  need(wrapper[k]is False,'wrapper scope changed: '+k)
 if 'observation_schema'in wrapper:
  need(wrapper['observation_schema']=='hepta.numeric.instrumentation-observation.v2' and wrapper['preflight_only']is False,'numeric observation variant')
  for k in ['probe_load_attempted','probe_loaded','native_entered','native_returned']:need(wrapper[k]is True,'complete conservative JNI boundary: '+k)
  need(wrapper['phase']=='native_returned','actual JNI returned')
 else:
  need(args['instrumentation_apk_sha256']=='202d2142267262a7e8a396c851665411b2a2361b637383bf19349eec9eb9a6ca','only exact original wrapper may lack new observation flags')
 calls=[c for c in outer['commands']if c['label']=='am-instrument-once'];need(len(calls)==1 and calls[0]['returncode']==0,'one successful ordinary instrumentation command')
 am=calls[0];need(am['stdout']['path']==str(folder/'am-instrument-once.stdout') and am['stderr']['path']==str(folder/'am-instrument-once.stderr'),'original AM stream paths')
 text=checked(am['stdout']).decode('utf-8','strict');checked(am['stderr'])
 reports=re.findall(r'^INSTRUMENTATION_RESULT: receipt=(.*)$',text,re.M)
 need(re.findall(r'^INSTRUMENTATION_CODE:\s*(-?\d+)\s*$',text,re.M)==['-1']
      and re.findall(r'^INSTRUMENTATION_RESULT: passed=(.*)$',text,re.M)==['true']
      and len(reports)==1 and decode(reports[0])==wrapper,'AM completion matches saved wrapper')
 need(int(args['events_per_case'])==outer['events_per_case']==native['events_per_case_limit'],'same selected suite')
 need(args['output_dir']==outer['app_candidate']+'/'+folder.name,'same dedicated result directory')
 return evidence,{'mode':mode,'target_apk_sha256':args['target_apk_sha256'],'test_apk_sha256':args['instrumentation_apk_sha256'],
  'uid':native['uid'],'pid':native['pid'],'tid':native['tid'],'start_ticks':native['start_ticks'],
  'nonce':native['nonce'],'boot_id':native['boot_id'],'candidate':outer['canonical_candidate'],
  'started_boottime_ns':native['started_boottime_ns'],'finished_boottime_ns':native['finished_boottime_ns'],
  'original_deadline_boottime_ns':deadline,'known_cleanup_from_native_receipt':True,
  'wrapper_timings_ns':{k:wrapper[k] for k in ['java_preflight_ns','native_call_ns']},
  'inputs':[ref(folder/'RESULT.json'),ref(folder/'INVOCATION.json'),am['stdout'],am['stderr'],ref(evidence/'INSTRUMENTATION.json')]}

def pair(left,right):
 for k in ['target_apk_sha256','test_apk_sha256','uid','boot_id','candidate']:
  need(left[k]==right[k],'pair outer identity differs: '+k)
 need(left['nonce']!=right['nonce'] and (left['pid'],left['start_ticks'])!=(right['pid'],right['start_ticks']), 'two separate one-shot invocations')
 need(left['finished_boottime_ns']<=right['started_boottime_ns'],'serialized old11 then grouped6 required')
