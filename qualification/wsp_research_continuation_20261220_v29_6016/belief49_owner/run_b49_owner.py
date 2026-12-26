"""One isolated actual MCP patch and original-owner restore of the stored B49.

No numerical planner, model, training, KKT, or production pointer is invoked.
The existing qualified client and installed native owner are reused unchanged.
"""
from pathlib import Path
import argparse,hashlib,json,os,queue,resource,shutil,stat,sys,time,traceback,zipfile
sys.dont_write_bytecode=True
HELPER=Path(__file__).resolve().parent/'mcp_fixture_client.py'
if HELPER.is_symlink() or hashlib.sha256(HELPER.read_bytes()).hexdigest()!='5c0dd909b9cd0f214387725294150d93496e79d790f6f72dfe9a889dcdfd5351':
 raise ValueError('qualified client bytes must be verified before importing it')
sys.path.insert(0,str(HELPER.parent))
from mcp_fixture_client import Mcp

START=time.monotonic();CPU=time.process_time();OUT=None
KEY='wsp601614-belief49-actual-f32-owner-20261220-v1'
def need(v,m):
 if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def write(p,v):
 b=v if isinstance(v,bytes) else enc(v)
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def read(p,cap):
 need(p.is_absolute() and p.resolve()==p and p.is_file() and not p.is_symlink(),'canonical regular file')
 s=p.stat();need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=cap,'bounded singly linked file')
 with p.open('rb') as f:b=f.read(cap+1)
 a=p.stat();fields=('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')
 need(tuple(getattr(s,k) for k in fields)==tuple(getattr(a,k) for k in fields) and len(b)==s.st_size,'stable complete bytes')
 return b
def pin(p,item,cap=1<<20):
 b=read(p,cap);need((len(b),sha(b))==(item['bytes'],item['sha256']),'pinned bytes '+p.name);return b
def stream_copy_pin(src,dst,item):
 need(src.is_absolute() and src.resolve()==src and not src.is_symlink(),'canonical existing binary')
 before=src.stat();need(before.st_nlink==1 and before.st_size==item['bytes'],'original binary extent')
 h=hashlib.sha256();n=0
 with src.open('rb') as s,dst.open('xb') as d:
  while True:
   b=s.read(1<<20)
   if not b:break
   h.update(b);n+=len(b);d.write(b)
  d.flush();os.fsync(d.fileno())
 after=src.stat();fields=('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')
 need(tuple(getattr(before,k) for k in fields)==tuple(getattr(after,k) for k in fields),'existing binary unchanged during private copy')
 need((n,h.hexdigest())==(item['bytes'],item['sha256']),'complete executed binary identity')
 dst.chmod(0o500)
 return {'bytes':n,'sha256':h.hexdigest(),'source_stat':{k:getattr(before,k) for k in fields},'private_executed_path':str(dst)}
class RecordedMcp(Mcp):
 def request(self,method,params):
  self.sequence+=1;seq=self.sequence;need(seq<=4,'initialize/catalog/two-tool request cap')
  wire={'jsonrpc':'2.0','id':seq,'method':method,'params':params}
  row={'sent':wire,'stdout_line_text':[],'capture_scope':'complete decoded UTF-8 lines, not OS raw byte capture'}
  write(OUT/('request-%02d.started.private.json'%seq),row)
  try:
   self.send(wire);deadline=min(START+85,time.monotonic()+30);size=0
   for unused in range(64):
    line=self.lines.get(timeout=max(.001,deadline-time.monotonic()))
    need(line is not None,'MCP response before EOF');size+=len(line.encode());need(size<=4<<20,'bounded complete RPC')
    row['stdout_line_text'].append(line);reply=json.loads(line)
    if reply.get('id')==seq:
     row['decoded_response']=reply;need('error' not in reply,'RPC response error')
     return reply['result']
   raise ValueError('excess unrelated MCP messages')
  finally:write(OUT/('request-%02d.returned.private.json'%seq),row)
def environment():
 resource.setrlimit(resource.RLIMIT_CPU,(45,46));resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
 resource.setrlimit(resource.RLIMIT_FSIZE,(134217728,134217728));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 available=sorted(os.sched_getaffinity(0));need(bool(available),'available affinity');os.sched_setaffinity(0,{available[0]})
 current=os.getpriority(os.PRIO_PROCESS,0);need(current<=15,'do not raise inherited priority')
 if current<15:os.nice(15-current)
 os.environ.update(TOKIO_WORKER_THREADS='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',RAYON_NUM_THREADS='1')
 for name in tuple(os.environ):
  if name.startswith(('HEPTA_TEST_','HEPTA_HIA_')):del os.environ[name]
 group_text=Path('/proc/self/cgroup').read_text();groups=[v.split(':',2)[2] for v in group_text.splitlines() if v.startswith('0::')]
 need(len(groups)==1,'observed unified cgroup');group=Path('/sys/fs/cgroup')/groups[0].lstrip('/')
 observed={n:(group/n).read_text() for n in ('cpu.max','cpu.stat','memory.max','memory.current','memory.peak','pids.current')}
 need(observed['memory.max'].strip()=='1073741824','actual aggregate MemoryMax1GiB')
 q,t=map(int,observed['cpu.max'].split());need(q==t,'actual aggregate CPUQuota100percent')
 return group,{'cgroup':groups[0],'rlimit_cpu':[45,46],'rlimit_AS':1073741824,'affinity':sorted(os.sched_getaffinity(0)),
 'nice':os.getpriority(os.PRIO_PROCESS,0),'initial_cgroup':observed,'CPU_limit_scope':'per process inherited; cgroup is one-core bandwidth, not aggregate45CPU budget'}
def verify_owner(receipt,expected_bytes,expected_source,p,state):
 need(receipt['schema']=='hepta.weight.native-cohort-receipt.v1' and receipt['sha256']==sha(expected_bytes) and
 receipt['source_sha256']==expected_source and receipt['all_members_verified'] is True,'complete owner receipt')
 need(receipt['production_eligible'] is False and receipt['incumbent_pointer_modified'] is False and receipt['source_modified'] is False and
 receipt['behavior_evaluated'] is False and receipt['optimizer_state_migrated'] is False,'research immutable artifact only')
 need(receipt['training_contract']=={'policy':'inference_only'} and receipt['members']==2 and receipt['reused'] is False,'new complete two-tensor cohort')
 native=receipt['hia_patch'];need(native['ffi_return_word']==0 and native['batch_records']==49,'actual native49 patch return')
 need(native['identity']==p['kernel_identity'],'original complete installed HIA identity')
 path=Path(receipt['artifact_path']);manifest=Path(receipt['manifest_path']);journal=Path(receipt['journal_path'])
 need(path==state/'weight-artifacts-v1'/receipt['artifact_id']/'model.safetensors' and manifest==path.parent/'manifest.json' and
 journal.parent==state/'weight-cohort-journal-v1','original confined owner storage')
 need(read(path,32768)==expected_bytes,'entire17592 owner artifact readback')
 doc=json.loads(read(manifest,524288));need(doc['target_sha256']==sha(expected_bytes),'manifest target whole identity')
 for name in ('intent.json','outcome.json'):need((journal/name).is_file(),'durable owner '+name)
 return doc
def archive(root,excluded,quiescent):
 files=[];total=0
 for f in sorted(root.rglob('*')):
  if not f.is_file() or f in excluded:continue
  need(not f.is_symlink(),'retain ordinary artifacts only')
  b=read(f,8<<20);total+=len(b);need(total<=16<<20,'complete retained small artifacts cap')
  files.append((str(f.relative_to(root)),b))
 manifest={'schema':'hepta.belief49-owner-complete-archive.v1','key':KEY,'files':[{'path':n,'bytes':len(b),'sha256':sha(b)} for n,b in files],
 'complete_after_observed_normal_MCP_exit':quiescent,'may_be_an_incomplete_snapshot_if_MCP_state_unknown':not quiescent,
 'excluded_large_executable':'Private executed binary remains on desktop, full hash in BINARY_IDENTITY.json; no inputs/state/failed results excluded'}
 target=root/'ACTUAL_OWNER_OUTPUTS.private.zip'
 with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for n,b in files:z.writestr(n,b)
  z.writestr('ARCHIVE_MANIFEST.json',enc(manifest))
 with zipfile.ZipFile(target) as z:
  need(len(z.namelist())==len(files)+1,'complete archive members')
  for n,b in files:need(z.read(n)==b,'complete archive original bytes')
 b=read(target,16<<20);return {'path':str(target),'bytes':len(b),'sha256':sha(b),'members':len(files)+1,'all_bytes_verified':True,'quiescent':quiescent}

def main():
 global OUT
 ap=argparse.ArgumentParser();ap.add_argument('--protocol',required=True);ap.add_argument('--sha256',required=True);args=ap.parse_args()
 protocol_path=Path(args.protocol);raw=read(protocol_path,65536);need(sha(raw)==args.sha256,'frozen protocol full SHA');p=json.loads(raw)
 need(p['key']==KEY and p['schema']=='hepta.belief49-owner-two-call.v1','one fixed execution key')
 root=Path(p['remote_root']);assets=root/'assets';OUT=root/'output'
 need(protocol_path==assets/'PROTOCOL_FROZEN.json' and Path(__file__).resolve()==assets/'run_b49_owner.py','fixed original driver paths')
 OUT.mkdir(mode=0o700,exist_ok=False);os.umask(0o077)
 write(OUT/'CLAIM.json',{'key':KEY,'protocol_sha256':args.sha256,'pid':os.getpid(),'automatic_retry':False})
 client=None;closed=None;group=None;calls=[];error=None;binary=None;binary_receipt=None;input_bytes={};sources_unchanged=False
 counts={'tool_calls_started':0,'tool_calls_returned':0,'native_patch_receipts_verified':0,'MCP_process_launch_attempts':0,'MCP_initialized_processes':0,
 'new_candidates':0,'new_model_or_DP_calls':0,'new_training_or_optimizer_calls':0,'new_builds':0,'old_qualification_replays':0}
 result={'schema':'hepta.belief49-owner-actual-two-call-result.v1','key':KEY,'passed':False,
 'production_admission':False,'incumbent_pointer_modified':False,'automatic_retry':False,
 'crash_recovery_exercised':False,'quality_or_NDU_admission':False,'recovery_scope':'same original owner inverse into a new immutable artifact; no live incumbent switch'}
 try:
  group,limits=environment();write(OUT/'OBSERVED_RESOURCE_ENVELOPE.json',limits)
  need(p['maximum_tool_calls']==2 and p['maximum_native_patch_receipts']==2 and p['maximum_model_or_DP_calls']==0,'frozen finite work')
  need(os.statvfs(root).f_bavail*os.statvfs(root).f_frsize>=256<<20,'space for exact private binary plus retained artifacts')
  for item in p['assets']:
   name=item['path'];need(Path(name).name==name,'flat bound assets');input_bytes[name]=pin(assets/name,item)
  need(set(input_bytes)=={x.name for x in assets.iterdir()}-{'PROTOCOL_FROZEN.json'},'no unbound assets')
  exact=json.loads(input_bytes['EXACT_BINDING_RESULT.json']);need(exact['passed'] is True and exact['all196_original_R4_verified'] is True and
   exact['all50_retained_ideal_intervals_independently_matched'] is True and exact['actually_changed_words']==49,'complete original exact word admission')
  parent=input_bytes['BP4.safetensors'];candidate=input_bytes['CANDIDATE_B49.safetensors']
  need(sha(parent)==p['parent_sha256'] and sha(candidate)==p['candidate_sha256'],'both complete fixed checkpoint identities')
  binary=root/'executed-mcp';binary_receipt=stream_copy_pin(Path(p['binary']['path']),binary,p['binary']);write(OUT/'BINARY_IDENTITY.json',binary_receipt)
  for role in ('kernel','profile'):
   item=p[role];b=pin(Path(item['path']),item,131072)
   need(b==input_bytes['f32_patch_batch.so' if role=='kernel' else 'f32_patch_batch.profile.json'],'old installed artifact and retained full original agree')
  cfg={'state_dir':str(root/'state'),'controller_workspace_roots':[str(root)],
   'hosts':{'fixture':{'ssh_target':'unused-never-contacted','remote_state_dir':str(root/'unused'),'allow_execute':False,'allow_write':False}},
   'weight_cohort_hia':{'kernel_path':str(assets/'f32_patch_batch.so'),'profile_path':str(assets/'f32_patch_batch.profile.json'),'profile_sha256':p['profile']['sha256']}}
  config=root/'CONFIG.private.json';write(config,cfg);state=root/'state'
  edits=json.loads(input_bytes['ELEMENT_EDITS.private.json']);request={
   'request_id':p['patch_request_id'],'path':str(assets/'BP4.safetensors'),'expected_sha256':p['parent_sha256'],
   'identity':p['identity'],**edits}
  # Match the unchanged owner's canonical request order; original edit file stays byte-identical.
  request['members'].sort(key=lambda m:m['tensor_name'])
  for member in request['members']:member['edits'].sort(key=lambda e:e['index'])
  need(sum(len(m['edits']) for m in request['members'])==49 and request['maximum_update_l2_norm']==1.5,'original49 stored edits and transport bound')
  write(OUT/'PATCH_REQUEST_FROZEN.private.json',request)
  counts['MCP_process_launch_attempts']+=1;client=RecordedMcp(binary,config,OUT/'MCP.stderr');counts['MCP_initialized_processes']+=1
  catalog=client.request('tools/list',{});entries={v['name']:v for v in catalog['tools']}
  for name in ('weight_cohort_patch','weight_cohort_restore'):
   need(name in entries,'actual registered original tool '+name)
   schema=entries[name]['inputSchema'];need(schema.get('additionalProperties') is False,'closed actual owner schema')
   need(not any(k in schema['properties'] for k in ('kernel_path','profile_path','weight_cohort_hia')),'request cannot choose native backend')
  write(OUT/'OWNER_CATALOG_ENTRIES.json',{k:entries[k] for k in ('weight_cohort_patch','weight_cohort_restore')})
  def call(label,name,arguments):
   need(len(calls)<2,'maximum2 actual tools');row={'label':label,'tool':name,'arguments':arguments};calls.append(row)
   counts['tool_calls_started']+=1;write(OUT/('CALL_%02d.started.private.json'%len(calls)),row)
   try:
    answer=client.request('tools/call',{'name':name,'arguments':arguments});row['response']=answer;counts['tool_calls_returned']+=1
    need(not answer.get('isError'),'actual owner tool succeeded '+name)
    parsed=json.loads(answer['content'][0]['text']);row['parsed']=parsed;return parsed
   finally:write(OUT/('CALL_%02d.returned.private.json'%len(calls)),row)
  patched=call('preselected_B49_patch','weight_cohort_patch',request)
  first=verify_owner(patched,candidate,p['parent_sha256'],p,state);need(first['request']==request,'owner manifest exact forward request')
  counts['native_patch_receipts_verified']+=1
  for receipt in (patched,):
   budget=receipt['global_budget'];need(budget['within_budget'] is True and budget['elements_checked']==49 and
    budget['radius_f64_bits']=='3ff8000000000000' and budget['squared_update_unit_exponent']==-298,'original exact native global norm owner')
   n=int(exact['owner_step_squared_distance']['numerator']);d=int(exact['owner_step_squared_distance']['denominator'])
   need(int(budget['squared_update_units_hex'],16)*d==n*(1<<298),'owner norm equals independent exact stored-word distance')
  write(OUT/'RESTORE_DECISION.json',{'reason':'frozen functional qualification cleanup; full2288/NDU/deployment gates unqualified',
   'same50_actual_scientific_failure_asserted':False,'restoration_planned_before_any_actual_MCP':True,'candidate_artifact_id':patched['artifact_id']})
  inverse={'request_id':p['restore_request_id'],'artifact_id':patched['artifact_id']}
  restored=call('same_original_owner_inverse','weight_cohort_restore',inverse)
  second=verify_owner(restored,parent,p['candidate_sha256'],p,state)
  need(second['parent_artifact_id']==patched['artifact_id'] and second['restored_source_sha256']==p['parent_sha256'],'inverse bound to exact original generation')
  need(restored['global_budget']==patched['global_budget'],'same exact inverse norm')
  need(second['request']['identity']==request['identity'] and second['request']['request_id']==p['restore_request_id'],'same inverse provenance and fixed request')
  inverse_expected=json.loads(json.dumps(request));inverse_expected['request_id']=p['restore_request_id']
  inverse_expected['path']=patched['artifact_path'];inverse_expected['expected_sha256']=p['candidate_sha256']
  for member in inverse_expected['members']:
   for edit in member['edits']:edit['expected_hex'],edit['replacement_hex']=edit['replacement_hex'],edit['expected_hex']
  need(second['request']==inverse_expected,'owner manifest contains the exact canonical inverse request')
  counts['native_patch_receipts_verified']+=1
  need(pin(assets/'BP4.safetensors',next(x for x in p['assets'] if x['path']=='BP4.safetensors'))==parent,'original BP4 unchanged')
  need(read(Path(patched['artifact_path']),32768)==candidate,'candidate immutable after original-owner inverse')
  result.update(passed=True,patched_artifact_id=patched['artifact_id'],restored_artifact_id=restored['artifact_id'],
   full_candidate_bytes_equal=True,full_restored_BP4_bytes_equal=True,original_parent_unchanged=True,candidate_artifact_unchanged_after_inverse=True,
   exact_original_R4_retained=True,owner_step_norm_matches_independent_integer_check=True,actual_tool_names=['weight_cohort_patch','weight_cohort_restore'])
 except BaseException as e:error={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()};result['passed']=False
 finally:
  if client is not None:
   try:closed=client.close()
   except BaseException as e:
    result['passed']=False;result['close_error']={'type':type(e).__name__,'message':str(e)}
  try:
   for item in p['assets']:need(pin(assets/item['path'],item)==input_bytes[item['path']],'all source/input pins after')
   need(read(protocol_path,65536)==raw,'protocol unchanged')
   if binary is not None and binary.exists():pin(binary,p['binary'],128<<20)
   sources_unchanged=True
  except BaseException as e:result['passed']=False;result['pin_error']={'type':type(e).__name__,'message':str(e)}
 result.update(error=error,close=closed,counts=counts,sources_unchanged=sources_unchanged,
  parent_CPU_seconds=time.process_time()-CPU,wall_seconds=time.monotonic()-START,
  reaped_MCP_child_CPU_seconds=resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
  parent_maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
 if closed is None or not closed.get('graceful_exit') or counts['native_patch_receipts_verified']!=2:result['passed']=False
 if group is not None:
  try:result['final_cgroup']={n:(group/n).read_text() for n in ('cpu.stat','memory.peak','pids.current')}
  except BaseException as e:result['resource_readback_error']=str(e);result['passed']=False
 write(OUT/'RESULT.json',result)
 try:
  quiescent=bool(closed is not None and closed.get('graceful_exit')) or counts['MCP_process_launch_attempts']==0
  a=archive(root,{binary} if binary is not None else set(),quiescent);write(root/'OUTPUT_ARCHIVE_RECEIPT.json',a)
 except BaseException as e:
  a=None;write(root/'ARCHIVE_FAILURE.json',{'error':str(e),'all_original_files_remain_at_runtime':True})
 complete=bool(result['passed'] and a is not None and a['all_bytes_verified'] and a['quiescent'])
 final={'key':KEY,'passed':complete,'functional_result_passed':result['passed'],'counts':counts,'error':error,'archive':a,'result_path':str(OUT/'RESULT.json')}
 write(root/'COMPLETION_RECEIPT.json',final);print(json.dumps(final,sort_keys=True),flush=True)
 return 0 if complete else 2
if __name__=='__main__':sys.exit(main())
