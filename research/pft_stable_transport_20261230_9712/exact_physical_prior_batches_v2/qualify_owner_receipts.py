"""Bounded stdlib producer/consumer fixtures, not cloud admission."""
import copy,hashlib,json,os,platform,resource,sys,time,types
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()
def require(ok,msg):
 if not ok:raise AssertionError(msg)
def main():
 require(len(sys.argv)==3,'Protocol path/SHA')
 raw=Path(sys.argv[1]).read_bytes();require(len(raw)<=65536 and pin(raw)['sha256']==sys.argv[2],'External qualification protocol')
 p=json.loads(raw);require(p['schema']=='pft.normal-owner-consumer-stdlib-qualification.v1','Qualification scope')
 resource.setrlimit(resource.RLIMIT_CPU,(5,6));resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20))
 resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,1<<20));resource.setrlimit(resource.RLIMIT_NOFILE,(32,32));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});os.setpriority(os.PRIO_PROCESS,0,15);os.umask(0o077)
 out=ROOT/'qualification_attempt1';out.mkdir(mode=0o700,exist_ok=False)
 started=time.monotonic();cpu=time.process_time();counts={'matching_receipts':0,'mismatches_rejected':0,'after_transition':0,'bad_after_rejected':0,'file_read':0,'file_aliases_rejected':0,'missing_runtime_rejected':0}
 result={'schema':'pft.normal-owner-consumer-stdlib-result.v1','status':'STARTED','scope':'local fixtures; resource values synthetic, not a cloud resource observation','actual_cloud_admission':False,'same_pid_exec_path_executed':False,'new_Gram':0,'new_model_forward':0,'new_provider_requests':0}
 def read_source(name):
  b=(ROOT/name).read_bytes();require(pin(b)==p['sources'][name],'Frozen source '+name);return b
 def load(name,module_name):
  m=types.ModuleType(module_name);m.__file__=str(ROOT/name);exec(compile(read_source(name),m.__file__,'exec'),m.__dict__);return m
 def rejected(call):
  try:call()
  except (ValueError,OSError):return
  raise AssertionError('Expected refusal did not occur')
 try:
  for name in p['sources']:read_source(name)
  consumer=load('owner_receipts.py','fixture_consumer')
  producer=load('reviewed_normal_owner/colab_private_cpu600.py','fixture_producer')
  protocol={'schema':'pft.real-physical-prior-normal-owner-contract.v2','state':'FROZEN_OWNER_RECEIPTS_REQUIRED',
   'request_identity':'local-owner-fixture-no-provider','requested_resource_profile':consumer.REQUEST_PROFILE,
   'expected_runtime':{'python_version':platform.python_version(),'distribution_versions':{'numpy':'fixture-not-imported','threadpoolctl':'fixture-not-imported'}},
   'source_archive':{'identity':pin(b'fixture archive')},
   'input':{k:{'identity':pin(k.encode())} for k in ('basis','global_contract','batch_contract')},
   'owner_expectations':{'protocol_module_sha256':consumer.OWNER_PROTOCOL_SHA256,'process_profile':consumer.PROCESS_PROFILE,
     'manifest_binding':'entry-constant-sha256','entry_binding':'normal-owner-code-sha256','completion':'external-normal-terminal-and-after-input-receipt'}}
  body=canonical(protocol);rows=consumer.expected_inventory(protocol,body);entry=pin(b'fixture entry')
  ident={'job_id':'fixture-job','payload_sha256':'a'*64,'endpoint':'fixture://no-provider','kernel_id':'fixture-kernel','session_id':'fixture-session'}
  payload={**ident,'code_sha256':entry['sha256'],'private_inputs':{'manifest_sha256':'b'*64,'files':rows,'total_bytes':sum(x['bytes'] for x in rows),
    'router_binding':{'task_id':protocol['request_identity'],'intent_sha256':'c'*64,'account_identity_sha256':'d'*64}}}
  inputs=out/'unmaterialized-fixture-inputs'
  before=producer.attestation(payload,inputs,after=False)
  res={'schema':'hepta-colab-private-process-resource-cpu600-v1','profile':producer.PROCESS_PROFILE,'identity':ident,'code_sha256':entry['sha256'],
   'actual_rlimits':{'CPU':[550,560],'AS':[16<<30,16<<30],'FSIZE':[4<<20,4<<20],'NOFILE':[64,64],'CORE':[0,0]},
   'affinity':[0],'nice':15,'python':sys.version,'python_executable':sys.executable,'pid':os.getpid(),'cgroup_enforced':False,'source_imports_before_limits':False}
  producer.verify_resource_receipt(res,payload)
  consumer.check_contract(protocol,body,pin(body)['sha256'])
  def check(i,r):return consumer.verify_receipt_values(i,r,protocol,body,'b'*64,entry,inputs)
  require(check(before,res)['owner_job_identity']==ident,'Matching original producer identity');counts['matching_receipts']+=1
  mutations=[
   ('kernel_identity','resource',('identity','kernel_id'),'different-kernel'),
   ('manifest_identity','input',('manifest_sha256',),'e'*64),
   ('entry_identity','resource',('code_sha256',),'f'*64),
   ('request_identity','input',('router_binding','task_id'),'different-request'),
   ('premature_after','input',('all_file_bytes_unchanged_after_child',),True),
   ('missing_resource_field','resource',('source_imports_before_limits',),'DELETE'),
   ('cpu_limit','resource',('actual_rlimits','CPU'),[551,560]),
   ('input_file_identity','input',('files',0,'sha256'),'0'*64)]
  refused=[]
  for name,which,keys,value in mutations:
   i,r=copy.deepcopy(before),copy.deepcopy(res);target=i if which=='input' else r
   for k in keys[:-1]:target=target[k]
   if value=='DELETE':del target[keys[-1]]
   else:target[keys[-1]]=value
   rejected(lambda:check(i,r));counts['mismatches_rejected']+=1;refused.append(name)
  rb=producer.canonical(res)
  link={'schema':'pft.normal-owner-before-link.v2','input_before':before,'resource_identity':pin(rb)}
  after=producer.attestation(payload,inputs,after=True)
  comparison=consumer.compare_after_input_receipt(link,producer.canonical(after),rb)
  require(comparison['scientific_completion_admitted'] is False and comparison['external_normal_terminal_and_payload_contract_still_required'] is True,'After receipt cannot alone complete science')
  counts['after_transition']+=1
  altered=copy.deepcopy(after);altered['router_binding']['intent_sha256']='e'*64
  rejected(lambda:consumer.compare_after_input_receipt(link,producer.canonical(altered),rb));counts['bad_after_rejected']+=1
  original=out/'owned-fixture.bin'
  with original.open('xb') as f:f.write(b'owner-file-fixture');f.flush();os.fsync(f.fileno())
  require(consumer.read_regular(original,64)==b'owner-file-fixture','Owned FD read');counts['file_read']+=1
  alias=out/'symlink-fixture';alias.symlink_to(original.name)
  rejected(lambda:consumer.read_regular(alias,64));counts['file_aliases_rejected']+=1;alias.unlink()
  hard=out/'hardlink-fixture';os.link(original,hard)
  rejected(lambda:consumer.read_regular(hard,64));counts['file_aliases_rejected']+=1;hard.unlink()
  absent=copy.deepcopy(protocol);absent['expected_runtime']=None;absent_raw=canonical(absent)
  rejected(lambda:consumer.check_contract(absent,absent_raw,pin(absent_raw)['sha256']));counts['missing_runtime_rejected']+=1
  require(counts==p['expected_counts'],'Exact bounded fixture counts')
  require('numpy' not in sys.modules and 'torch' not in sys.modules,'No numerical/model imports')
  for name in p['sources']:read_source(name)
  require(Path(sys.argv[1]).read_bytes()==raw,'Protocol bookend')
  result.update(status='PASSED_LOCAL_INTERFACE_FIXTURES',refused_mutations=refused,source_bookends_verified=True)
 except BaseException as error:
  result.update(status='FAILED_LOCAL_INTERFACE_FIXTURES',error_type=type(error).__name__,error=str(error)[:2000])
 result.update(counts=counts,top_level_cases=sum(counts.values()),protocol_identity=pin(raw),sources=p['sources'],
  entry_cpu_seconds=time.process_time()-cpu,entry_wall_seconds=time.monotonic()-started,
  maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
  actual_fixture_process={'pid':os.getpid(),'python':sys.version,'python_executable':sys.executable,
   'affinity':sorted(os.sched_getaffinity(0)),'nice':os.getpriority(os.PRIO_PROCESS,0),
   'rlimits':{n:list(resource.getrlimit(k)) for n,k in [('CPU',resource.RLIMIT_CPU),('AS',resource.RLIMIT_AS),
    ('FSIZE',resource.RLIMIT_FSIZE),('NOFILE',resource.RLIMIT_NOFILE),('CORE',resource.RLIMIT_CORE)]}},
  numerical_imports_present=[name for name in ('numpy','torch') if name in sys.modules])
 data=canonical(result);require(len(data)<=65536,'Bounded result')
 with (out/'RESULT.private.json').open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
 print(json.dumps({'status':result['status'],'cases':sum(counts.values()),'result':pin(data)},sort_keys=True))
 return 0 if result['status']=='PASSED_LOCAL_INTERFACE_FIXTURES' else 1
if __name__=='__main__':raise SystemExit(main())
