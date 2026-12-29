"""Independent bounded reader of the original failed B. No scientific replay.

Only saved archives, their expanded originals, and pinned reader modules are
opened. Descriptor bytes remain private; public results contain identities,
counts and protocol-only native callbacks. No target payload path is opened.
"""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from collections import Counter
import json,os,stat,sys,time,resource,signal,traceback,zipfile,gc
ROOT=Path(__file__).resolve().parent.parent
PLAN=json.loads((ROOT/'PLAN.json').read_text())
OUT=ROOT/'first_readonly_v1'
OLD=Path(PLAN['original_root'])/PLAN['original_output']
CHECKS=[];START=time.monotonic()

def alarm(*_):raise TimeoutError('Frozen120s read-only audit bound')
def check(n,ok,detail=None):
 CHECKS.append({'name':n,'passed':bool(ok),'detail':detail})
 if not ok:raise ValueError(n)
def token(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_nlink)
def raw(p,cap=8<<20):
 p=Path(p)
 if p.is_symlink():raise ValueError('No symlink original')
 with p.open('rb') as f:
  a=os.fstat(f.fileno())
  if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or a.st_size>cap:raise ValueError('Bounded single-link regular original')
  b=f.read(cap+1);z=os.fstat(f.fileno())
 if token(a)!=token(z) or len(b)!=a.st_size:raise ValueError('Original changed during read')
 return b

def ident(b):return {'bytes':len(b),'sha256':sha256(b).hexdigest()}
def fpin(p,cap=8<<20):return ident(raw(p,cap))
def obj(p):return json.loads(raw(p))
def save(n,o):
 p=OUT/n;p.parent.mkdir(parents=True,exist_ok=True)
 b=(json.dumps(o,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return dict(path=str(p),**ident(b))
def unwrap(v):
 if v.get('structuredContent') is not None:return v['structuredContent']
 a=[x['text'] for x in v.get('content',[]) if x.get('type')=='text']
 if len(a)!=1:raise ValueError('One actual tool return')
 return json.loads(a[0])
def safe_protocol(x):
 if type(x) is bytes:return {'bytes':len(x),'sha256':sha256(x).hexdigest(),'hex':x.hex()}
 if type(x) in (str,int,bool,float) or x is None:return x
 if type(x) in (tuple,list):return [safe_protocol(a) for a in x]
 if type(x) is dict:return {k:safe_protocol(v) for k,v in x.items()}
 raise TypeError('Unexpected native protocol value')
def archive_check(kind):
 root=OLD/kind;zp=OLD/(kind+'.original.zip');wanted=PLAN['archives'][kind]
 before=fpin(zp);check(kind+'/archive_whole',before=={k:wanted[k] for k in ('bytes','sha256')},before)
 mb=raw(root/'FILE_MANIFEST.json');m=json.loads(mb)
 check(kind+'/manifest_shape',set(m)=={'files','inventory_errors'} and m['inventory_errors']==[])
 pins=dict(m['files']);pins['FILE_MANIFEST.json']=ident(mb)
 live={p.relative_to(root).as_posix():fpin(p) for p in root.rglob('*') if p.is_file()}
 check(kind+'/all_expanded_members',live==pins and len(pins)==wanted['members'],{'members':len(pins)})
 with zipfile.ZipFile(zp) as z:
  infos=z.infolist();names=[i.filename for i in infos]
  check(kind+'/unique_members',len(names)==len(set(names)) and set(names)==set(pins))
  for i in infos:
   q=PurePosixPath(i.filename)
   check(kind+'/safe/'+i.filename,not q.is_absolute() and '..' not in q.parts and not i.is_dir() and not i.flag_bits&1 and i.compress_type==zipfile.ZIP_STORED and i.file_size==pins[i.filename]['bytes'])
   h=sha256();n=0
   with z.open(i) as f:
    while b:=f.read(1<<20):
     h.update(b);n+=len(b)
     if n>8<<20:raise ValueError('Member cap')
   check(kind+'/SHA_CRC_EOF/'+i.filename,{'bytes':n,'sha256':h.hexdigest()}==pins[i.filename])
 check(kind+'/archive_unchanged',fpin(zp)==before)
 return {'root':str(root),'archive':str(zp),'archive_identity':before,'manifest':ident(mb),'members':pins,'full_SHA_CRC_EOF':True}

def normal_check():
 by={}
 for p in PLAN['normal_originals']:
  b=raw(ROOT/'private'/p['name']);check('normal_pin/'+p['name'],ident(b)=={k:p[k] for k in ('bytes','sha256')});by[p['name']]=json.loads(b)
 rq=by['NORMAL_REQUEST.actual.json'];st=unwrap(by['START.original.tool.json']);s=unwrap(by['STATUS.latest.tool.json']);logs=unwrap(by['LOGS.latest.tool.json']);j=st['job']
 check('normal_original_identity',j['id']==s['job_id']==logs['job_id']==PLAN['original_job'] and j['idempotency_key']==PLAN['original_key'] and j['request_digest']==PLAN['original_request_digest'])
 check('normal_command_exact',all(j[k]==rq[k] for k in ('host','executable','args','cwd')) and rq['timeout_seconds']==1470 and rq['cpu_quota_percent']==100 and rq['memory_max_bytes']==2147483648 and rq['nice']==15)
 check('normal_exact_failed1',s['state']=='failed' and s['exit_code']==1 and all(s[k] is True for k in ('output_complete','output_durable','terminal_publication_confirmed')) and all(s[k] is False for k in ('timed_out','cancelled','automatic_retry')))
 streams={}
 for k in ('stdout','stderr'):
  v=logs[k];b=bytes.fromhex(v['bytes_hex']);check('normal_stream/'+k,v['offset']==0 and v['next_offset']==v['size']==len(b)==s['log_bytes'][k]['stored']==s['log_bytes'][k]['seen'] and v['eof'] is True and v['text'].encode()==b and not s['log_truncated'][k] and s['log_synced'][k] and s['log_errors'][k] is None)
  streams[k]=ident(b)
 check('normal_exact_lengths',streams['stdout']['bytes']==174 and streams['stderr']['bytes']==311)
 return {'job':PLAN['original_job'],'state':'failed','exit_code':1,'streams':streams,'no_retry_or_timeout':True,'original_request_digest':j['request_digest']}

def sources():
 source=OLD/'control/source';execution=OLD/'control/execution'
 check('source_manifest',fpin(source/'SOURCE_MANIFEST.json')['sha256']==PLAN['source_manifest_sha256'])
 mf=obj(source/'SOURCE_MANIFEST.json');check('source_full_set',mf['files']==PLAN['source_files'] and len(mf['files'])==76)
 for n,p in mf['files'].items():check('source/'+n,fpin(source/n)==p)
 ef=obj(execution/'EXECUTOR_MANIFEST.json');check('executor_manifest',fpin(execution/'EXECUTOR_MANIFEST.json')['sha256']==PLAN['executor_manifest_sha256'] and len(ef['files'])==6)
 for n,p in ef['files'].items():check('executor/'+n,fpin(execution/n)==p)
 for n,k,files in [('SOURCE_AFTER.json','source',mf['files']),('EXECUTOR_AFTER.json','executor',ef['files'])]:
  a=obj(OLD/'control'/n);check('outer_'+n,a['unchanged'] is True and a['files']==files and a['manifest_sha256']==PLAN[k+'_manifest_sha256'])
 a=obj(OLD/'science/SOURCE_AFTER.json');check('science_source_after',a=={'source_manifest_sha256':PLAN['source_manifest_sha256'],'files':mf['files'],'unchanged':True})
 return source,mf,ef

def phase_check(name,ledger,descriptor_pins):
 from mm4_readback import Session,receipt_matches
 p=OLD/'science/phases'/name;pr=obj(p/'FINAL_PREFIX.json');entries=pr['entries']
 check(name+'/failed_preserved',pr['schema']=='ndu.modal4.final-prefix.v1' and pr['phase_id']==name and pr['failed'] is True and pr['normal_success_not_inferred'] is True and pr['ledger']==ledger)
 check(name+'/entries_contiguous',all(e['sequence']==i+1 for i,e in enumerate(entries)))
 s=Session(p/'records');used=set();rows=[];requests={};returns={};native=[];descriptors=[]
 try:
  for e in entries:
   check(name+'/entry_ACK/'+str(e['sequence']),all(e[k] is True for k in ('recorded','data_durable','ack_returned')))
   names=[e['capture']['name']]+[x['name'] for x in e['parts']]
   check(name+'/unique_parts/'+str(e['sequence']),not any(n in used for n in names));used.update(names)
   v=s.view(e)
   try:
    stats=v.validate();r={'sequence':e['sequence'],'label':e['label'],'role':e['role'],'call_id':e['call_id'],'capture':e['capture'],'parts':e['parts'],'typed':stats};rows.append(r)
    if e['role']=='request':
     d=v.node(v.manifest['root']['ref']);keys={v.materialize(k):val for k,val in d['items']};rid=v.materialize(keys['id']);work=v.materialize(keys['work']);reserved=v.materialize(keys['reserved'])
     check(name+'/request_keys/'+str(rid),set(keys)=={'id','args','kwargs','work','reserved'} and rid==e['call_id'] and rid not in requests)
     requests[rid]=(e,work,reserved)
    elif e['role']=='return':
     check(name+'/one_return/'+str(e['call_id']),e['call_id'] not in returns);returns[e['call_id']]=e
     if e['label']=='mm4.target.descriptor_source_read:return':
      b=v.materialize();check(name+'/descriptor_raw_type',type(b) is bytes);d=json.loads(b);dp=descriptor_pins[len(descriptors)]
      check(name+'/descriptor_original_words/'+str(len(descriptors)),ident(b)=={k:dp[k] for k in ('bytes','sha256')})
      descriptors.append({'ordinal':d['row']['candidate_index'],'episode_id':d['row']['id'],'raw':ident(b),'targets':[{'name':x['name'],'bytes':x['bytes'],'sha256':x['sha256']} for x in d['targets']]})
      b=d=None
    elif e['role']=='native':native.append(safe_protocol(v.materialize()))
   finally:v.close()
  check(name+'/no_hidden_frames',used==set(s.index['captures']) and not s.index['events'])
  check(name+'/ledger_request_count',len(requests)==len(ledger['rows']))
  zero={k:0 for k in ledger['reserved']};acc=dict(zero)
  for rid,l in enumerate(ledger['rows'],1):
   e,work,reserved=requests[rid]
   check(name+'/request_link/'+str(rid),l['id']==rid and e['label']==l['label']+':request' and receipt_matches(l['request_receipt'],e,name) and work==l['work'])
   for k,v in work.items():acc[k]+=v
   check(name+'/reservation_words/'+str(rid),acc==reserved)
   if l['returned']:
    rt=returns[rid];check(name+'/return_link/'+str(rid),l['return_retained'] is True and rt['label']==l['label']+':return' and receipt_matches(l['return_receipt'],rt,name) and e['sequence']<rt['sequence'])
   else:
    check(name+'/failed_no_return/'+str(rid),rid not in returns and l['return_retained'] is False)
    fr=[z for z in entries if z['sequence']==l['failure_receipt']['sequence']];check(name+'/failure_receipt/'+str(rid),len(fr)==1 and receipt_matches(l['failure_receipt'],fr[0],name))
  check(name+'/no_new_physical_work',ledger['reserved']==ledger['returned_work']==zero==acc)
  result={'phase':name,'failed':True,'normal_success_not_inferred':True,'logical_entries':len(entries),'physical_captures':len(s.index['captures']),'frames':s.index['frame_count'],'events':len(s.index['events']),'journal':{'bytes':s.index['bytes'],'sha256':s.index['sha256']},'checkpoint':s.index['durability_checkpoint'],'roles':dict(Counter(e['role'] for e in entries)),'named_attempted':len(requests),'named_returned':len(returns),'named_failed':len(requests)-len(returns),'open_calls':pr['open_calls'],'entries':rows,'native_callbacks':native,'descriptor_metadata':descriptors,'capture_wall_seconds':pr['capture_wall_seconds'],'capture_cpu_seconds':pr['capture_cpu_seconds'],'phase_wall_seconds':pr['wall_seconds'],'storage_timing':pr['timing']}
  return result
 finally:s.close()

def main():
 OUT.mkdir(mode=0o700,parents=False,exist_ok=False);os.umask(0o077)
 resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_CPU,(110,130));resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30));signal.signal(signal.SIGALRM,alarm);signal.alarm(120)
 success=False;error=None;result=None
 try:
  normal=normal_check();archives={k:archive_check(k) for k in ('science','control')};source,mf,ef=sources()
  for k,v in archives.items():save(k.upper()+'_ARCHIVE_MEMBER_IDENTITIES.json',v)
  # Only six pinned read-only modules are imported. No registered live class
  # construction, model, codecs, native client, worker or target reader.
  sys.path[:0]=[str(source/'runner'),str(source/'vendor')]
  import mm4_readback
  original_imports={n:m for n,m in sys.modules.items() if getattr(m,'__file__',None) and str(Path(m.__file__).resolve()).startswith(str(source.resolve())+'/')}
  check('only_readonly_imports',set(original_imports)==set(PLAN['reader_module_allowlist']),list(original_imports))
  process=obj(OLD/'science/PROCESS.json');failed=obj(OLD/'science/STUDY_FAILED_PREFIX.json');control=obj(OLD/'science/ACTUAL_PHASE_CONTROL.json');child=obj(OLD/'control/CHILD_PROCESS.original.json');receipt=obj(OLD/'OUTER_RECEIPT.json');sr=obj(OLD/'control/science.RECEIPT.json')
  check('outer_science_remain_failed',process['status']=='FAILED' and not receipt['passed'] and not sr['passed'] and process['finalization_errors']==receipt['finalization_errors']==sr['finalization_errors']==[])
  check('child_original_failed1',child['exit_code']==1 and not child['timed_out'] and not child['automatic_retry'] and not child['stream_limit_exceeded'] and not child['supervision_errors'])
  check('original_file_not_found',failed['error']['type']=='FileNotFoundError' and failed['error']['message'].endswith("/private_after_A_R/02/private/targets/0.raw'") and control['original_exception']==failed['error'])
  check('phase_boundary',failed['stage']==control['stage']=='baseline_score' and control['actual_named_calls']=={'targets':7,'baseline_score':1} and failed['completed_phase_references']==failed['completed_compact_results']=={})
  target=failed['target_source_record'];check('descriptor2_payload0_decode0',(target['descriptor_reads'],target['payload_reads'],target['decodes'])==(2,0,0) and target['failed'] and target['source_retries']==target['source_target_postcheck_rereads']==0)
  check('actual_IO_order',[e['kind'] for e in target['events']]==['descriptor_attempt','descriptor_complete','descriptor_attempt','descriptor_complete','payload_attempt'])
  dp=[e['pin'] for e in target['events'] if e['kind']=='descriptor_complete']
  phases={k:phase_check(k,control['actual_recorder_ledgers'][k],dp if k=='targets' else []) for k in ('targets','baseline_score')}
  check('only_two_phases',{p.name for p in (OLD/'science/phases').iterdir()}=={'targets','baseline_score'})
  check('six_descriptor_returns',phases['targets']['named_attempted']==7 and phases['targets']['named_returned']==6 and phases['baseline_score']['named_attempted']==1 and phases['baseline_score']['named_returned']==0)
  callbacks=phases['baseline_score']['native_callbacks'];save('NATIVE_PROTOCOL_CALLBACKS.json',callbacks)
  ops=Counter((v.get('operation'),v.get('phase')) for v in callbacks)
  check('native_no_scientific_requests',not any('LINEARIZE' in json.dumps(v) or 'PULLBACK' in json.dumps(v) or 'VJP' in json.dumps(v) for v in callbacks))
  # Start/HELLO/abort are reported as actually retained, never rounded to0
  # just because the modal scalar-work ledger is all zero.
  save('COMPLETE_FAILED_PHASE_TYPED_READBACK.json',phases)
  a=obj(OLD/'science/STAGE_A_ADMISSION_RETURN.json');prior=a['A_work_seconds'];new=process['work_wall_seconds']
  check('budget_binding',0<=prior<600 and 0<=new<1200-prior)
  check('A_restore_success_not_replay',process['setup']['prior_A_admitted'] and process['setup']['restored_without_replay'] and process['setup']['native_copy'] and not process['setup']['study_returned'])
  check('no_complete_B_result',not (OLD/'science/RESULT.json').exists() and not (OLD/'science/ACTUAL_WORK_TIME.json').exists())
  check('no_training_or_new_output_phases',not any(k in phases for k in ('training','shared','direct','summary')))
  # Fixed sources and all original archive bytes remain unchanged after read.
  for n,p in mf['files'].items():check('source_after_read/'+n,fpin(source/n)==p)
  for k,v in archives.items():check('archive_after_read/'+k,fpin(Path(v['archive']))==v['archive_identity'])
  data={'original_normal':normal,'original_science_status':'FAILED','first_error':failed['error'],'secondary_finalization_error':process['error']['message'],'original_child':child,'target_IO_counts':{'descriptor_success':2,'payload_attempt':1,'payload_success':0,'decode':0,'retry':0},'phase_counts':{k:{j:v[j] for j in ('logical_entries','physical_captures','frames','events','roles','named_attempted','named_returned','named_failed')} for k,v in phases.items()},'new_model_forward':0,'new_hard_outputs':0,'new_training_updates':0,'native_scientific_LINEARIZE_VJP':0,'native_protocol_callback_count':len(callbacks),'native_protocol_operations':[{'operation':k[0],'phase':k[1],'count':v} for k,v in sorted(ops.items(),key=str)],'A_reused_without_replay':True,'original_A_work_seconds':prior,'B_failed_work_seconds':new,'A_plus_B_work_seconds':prior+new,'unused_of_original_1200_seconds':1200-prior-new,'stage_controller_elapsed_seconds':control['elapsed_seconds'],'original_user_CPU_seconds':process['user_cpu_seconds'],'original_system_CPU_seconds':process['system_cpu_seconds'],'original_max_RSS_KiB':process['max_rss_kib'],'original_outer_wall_seconds':receipt['total_wall_seconds'],'wall_not_attributed_entirely_to_model':True,'complete_archives':{k:{z:v[z] for z in ('archive','archive_identity','manifest','full_SHA_CRC_EOF')} for k,v in archives.items()},'no_new_target_payload_or_science':True,'private_descriptor_raw_not_exported':True,'does_not_authorize_recovery':True}
  result=save('RESULT.json',{'schema':'repo-audit.modal4-B-failure-readonly.result.v1','passed':True,'checks':len(CHECKS),'findings':data});success=True
 except BaseException as exc:
  error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()};save('AUDIT_FAILURE.json',error)
 finally:
  signal.alarm(0);save('CHECKS.json',{'passed':success,'count':len(CHECKS),'checks':CHECKS})
  usage=resource.getrusage(resource.RUSAGE_SELF);save('PROCESS.json',{'passed':success,'error':error,'elapsed_seconds':time.monotonic()-START,'user_cpu_seconds':usage.ru_utime,'system_cpu_seconds':usage.ru_stime,'max_rss_kib':usage.ru_maxrss,'original_B_failed_preserved':True,'new_scientific_calls':0,'new_target_payload_reads':0})
  files={p.relative_to(OUT).as_posix():fpin(p,32<<20) for p in OUT.rglob('*') if p.is_file()};save('FILE_MANIFEST.json',{'files':files})
  zp=ROOT/'first_readonly_v1.original.zip'
  with zipfile.ZipFile(zp,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
   for p in sorted(OUT.rglob('*')):
    if p.is_file():z.write(p,p.relative_to(OUT).as_posix())
  with zp.open('rb') as f:os.fsync(f.fileno())
  manifest=dict(files,**{'FILE_MANIFEST.json':fpin(OUT/'FILE_MANIFEST.json')})
  with zipfile.ZipFile(zp) as z:
   if set(z.namelist())!=set(manifest):raise ValueError('Audit archive names')
   for n,p in manifest.items():
    with z.open(n) as f:b=f.read(32<<20)
    if ident(b)!=p:raise ValueError('Audit archive complete SHA/CRC/EOF')
  receipt={'schema':'repo-audit.modal4-B-failure-readonly.receipt.v1','passed':success,'error':error,'result':result,'archive':{'path':str(zp),**fpin(zp,32<<20),'members':len(manifest)},'full_member_SHA_CRC_EOF':True,'original_B_status':'FAILED','new_scientific_calls':0,'new_target_payload_reads':0}
  rb=(json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode()
  with (ROOT/'first_readonly_v1.RECEIPT.json').open('xb') as f:f.write(rb);f.flush();os.fsync(f.fileno())
  print(json.dumps({'passed':success,'checks':len(CHECKS),'archive':receipt['archive'],'original_B_failed_preserved':True,'new_science':0},sort_keys=True))
 return 0 if success else 1

if __name__=='__main__':sys.exit(main())
