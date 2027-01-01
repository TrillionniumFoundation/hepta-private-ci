"""One approved Pocket4 metadata observation; no production replay or payload read."""
import datetime, hashlib, json, math, os, re, resource, selectors, signal, stat, subprocess, sys, time

EVENT = "wsp0b80-pocket4-catchup-meta-v1"
UNIT = "heptatrader-execution.service"
EXPECTED_UID = 1000
EXPECTED_EXE = "/home/alex/.local/share/heptatrader/execution-candidates/sdk-9682cca-20261027/payload/bin/hepta-ib-executiond"
ENV_FILE = "/home/alex/.config/heptatrader/execution.env"
RAW_LIMIT, STDOUT_LIMIT, GUARD_SECONDS = 196608, 32768, 8.0
ENV_KEYS = (
 "HEPTA_IB_EXECUTION_MODE", "HEPTA_IB_PAPER_OBSERVATION_ONLY", "HEPTA_IB_PAPER_USER_SCOPE",
 "HEPTA_IB_EXECUTION_GATEWAY_AGENT_ID", "HEPTA_IB_EXECUTION_DOMAIN_ID", "HEPTA_IB_PAPER_ACCOUNT",
 "HEPTA_IB_PAPER_CLIENT_ID", "HEPTA_IB_PAPER_MAX_GROSS_POSITION", "HEPTA_IB_PAPER_QUOTE_CONTRACTS",
 "HEPTA_EXECUTION_EXTERNAL_P1_CANARY_LMT_DAY", "HEPTA_EXECUTION_EXTERNAL_QUALIFICATION_LMT_DAY",
 "STATE_DIRECTORY", "CREDENTIALS_DIRECTORY", "HEPTA_OMS_REPLAY_MAX_BYTES",
 "HEPTA_OMS_REPLAY_MAX_RECORDS", "HEPTA_OMS_REPLAY_MAX_RECORD_BYTES")
PROPERTIES = ("MainPID", "ActiveState", "SubState", "InvocationID", "ExecMainStatus",
 "ExecMainStartTimestampMonotonic", "FragmentPath", "DropInPaths", "EnvironmentFiles")
KNOWN_REASONS = tuple("IB_FX_CASH_RESTART_CATCHUP_"+s for s in (
 "EXECUTION_INVALID", "BASELINE_INVALID", "JOURNAL_INVALID", "SUBMISSION_INVALID",
 "ACCEPTANCE_INVALID", "NOFILL_IDENTITY_INVALID", "NOFILL_CONFLICT"))
guard_start = time.monotonic()
written = content_read = component_opens = config_reads = config_bytes = proc_stat_reads = 0
meta_objects, command_rows, read_rows = set(), [], []
protocol_sha = source_sha = None
result = {"schema":"wsp.pocket4.catchup-meta.result.v1", "event":EVENT, "status":"STARTING",
 "environment_binding":"unresolved", "files":[], "config_files":[], "journal_log_views":[],
 "phase_b_authorized":False, "path_scope":"default execution/collector, not independent WATCH cohorts",
 "operations":{k:0 for k in ("broker_requests", "direct_socket_connects", "production_replay_calls",
 "production_init_calls", "production_prepare_private_state_calls", "production_writes", "production_locks",
 "model_calls", "encoder_calls", "training_steps", "dp_calls", "hfx1_body_bytes", "hfxr1_body_bytes",
 "journal_magic_bytes", "journal_other_body_bytes")},
 "ipc_scope":"Two fixed read-only system commands may use their own local system IPC; no application/broker socket probe."}

class Refusal(Exception):
 def __init__(self, code): self.code = code
def need(ok, code):
 if not ok: raise Refusal(code)
def wall_guard(): need(time.monotonic()-guard_start < GUARD_SECONDS, "PYTHON_WALL_LIMIT")
def timeout_handler(signum, frame): raise Refusal("PYTHON_WALL_LIMIT")
def cpu_usage():
 a,b=resource.getrusage(resource.RUSAGE_SELF),resource.getrusage(resource.RUSAGE_CHILDREN)
 return {"self_cpu_seconds":a.ru_utime+a.ru_stime, "waited_children_cpu_seconds":b.ru_utime+b.ru_stime,
  "total_accounted_cpu_seconds":a.ru_utime+a.ru_stime+b.ru_utime+b.ru_stime,
  "self_max_rss_kib":a.ru_maxrss,"waited_children_max_rss_kib":b.ru_maxrss}
def account_read(n):
 global content_read
 content_read += n
 need(content_read<=RAW_LIMIT,"AGGREGATE_READ_LIMIT")
def emit(x):
 global written
 b=(json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode()
 need(len(b)<=32768 and written+len(b)<=STDOUT_LIMIT,"SANITIZED_OUTPUT_LIMIT")
 sys.stdout.buffer.write(b);sys.stdout.buffer.flush();written+=len(b)

def child_limits():
 # Two sequential pager-free commands. For uid1000, NPROC1 prevents descendants.
 resource.setrlimit(resource.RLIMIT_CPU,(1,1))
 resource.setrlimit(resource.RLIMIT_AS,(128*1024*1024,128*1024*1024))
 resource.setrlimit(resource.RLIMIT_NPROC,(1,1))
def command_once(role,argv,cap):
 need(role not in {x['role'] for x in command_rows},'COMMAND_REPEATED')
 row={'role':role,'entered':False,'returned':False,'output_limit_bytes_combined':cap,
      'stdout_bytes':0,'stderr_bytes':0,'complete':False}
 command_rows.append(row)
 env=os.environ.copy();env.update({'LC_ALL':'C','SYSTEMD_PAGER':'','PAGER':'',
                                 'SYSTEMD_COLORS':'0','SYSTEMD_PAGERSECURE':'1'})
 proc=None;sel=selectors.DefaultSelector();streams={'stdout':bytearray(),'stderr':bytearray()}
 started=time.monotonic()
 try:
  proc=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
       env=env,close_fds=True,preexec_fn=child_limits,start_new_session=False)
  row['entered']=True
  for name,pipe in (('stdout',proc.stdout),('stderr',proc.stderr)):
   os.set_blocking(pipe.fileno(),False);sel.register(pipe,selectors.EVENT_READ,name)
  while sel.get_map():
   wall_guard();need(time.monotonic()-started<2.,'SUBCOMMAND_WALL_LIMIT')
   for key,_ in sel.select(.03):
    used=row['stdout_bytes']+row['stderr_bytes']
    block=os.read(key.fileobj.fileno(),min(4096,cap-used+1));account_read(len(block))
    if not block:sel.unregister(key.fileobj);continue
    row[key.data+'_bytes']+=len(block)
    need(row['stdout_bytes']+row['stderr_bytes']<=cap,'SUBCOMMAND_OUTPUT_LIMIT')
    streams[key.data].extend(block)
  proc.wait(timeout=max(.01,2.-(time.monotonic()-started)))
  row.update(returned=True,returncode=proc.returncode,complete=True)
  need(proc.returncode==0,'SUBCOMMAND_NONZERO')
  return bytes(streams['stdout'])
 finally:
  if proc is not None:
   if proc.poll() is None:proc.kill()
   try:proc.wait(timeout=.25);row.update(reaped=True,returncode=proc.returncode)
   except subprocess.TimeoutExpired:row['reaped']=False
   for pipe in (proc.stdout,proc.stderr):
    if pipe is not None:pipe.close()
  sel.close();row['wall_seconds']=time.monotonic()-started

def path_parts(path):
 need(isinstance(path,str) and path.startswith('/') and len(path)<=4096,'PATH_NOT_ALLOWED')
 parts=path.split('/')[1:]
 need(1<=len(parts)<=12 and all(x not in ('','.','..') for x in parts)
      and ':' not in path and all(32<ord(c)<127 for c in path),'PATH_NOT_ALLOWED')
 return parts
def remember_object(path):
 meta_objects.add(path);need(len(meta_objects)<=16,'METADATA_OBJECT_LIMIT')
def open_pinned(path,body=False):
 global component_opens
 parts=path_parts(path);remember_object(path)
 directory=os.open('/',os.O_PATH|os.O_DIRECTORY|os.O_CLOEXEC);component_opens+=1
 try:
  for part in parts[:-1]:
   component_opens+=1;need(component_opens<=256,'COMPONENT_OPEN_LIMIT')
   nxt=os.open(part,os.O_PATH|os.O_DIRECTORY|os.O_CLOEXEC|os.O_NOFOLLOW,dir_fd=directory)
   os.close(directory);directory=nxt
  component_opens+=1;need(component_opens<=256,'COMPONENT_OPEN_LIMIT')
  flags=os.O_CLOEXEC|os.O_NOFOLLOW
  flags|=(os.O_RDONLY|os.O_NOATIME) if body else os.O_PATH
  fd=os.open(parts[-1],flags,dir_fd=directory)
  try:meta=os.fstat(fd)
  except BaseException:os.close(fd);raise
  if stat.S_ISLNK(meta.st_mode):os.close(fd);raise Refusal('SYMLINK_REFUSED')
  return fd,meta
 finally:os.close(directory)
def fingerprint(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def public_metadata(s):
 kind='regular' if stat.S_ISREG(s.st_mode) else ('directory' if stat.S_ISDIR(s.st_mode) else 'other')
 return dict(kind=kind,device=s.st_dev,inode=s.st_ino,bytes=s.st_size,uid=s.st_uid,gid=s.st_gid,
   mode=oct(stat.S_IMODE(s.st_mode)),nlink=s.st_nlink,mtime_ns=s.st_mtime_ns,ctime_ns=s.st_ctime_ns)

def config_bytes_once(path,role):
 global config_reads,config_bytes
 config_reads+=1;need(config_reads<=4,'CONFIG_FILE_COUNT_LIMIT');fd=None
 row={'role':role,'raw_saved':False};result['config_files'].append(row)
 try:
  fd,meta=open_pinned(path,body=True);row['metadata']=public_metadata(meta)
  need(stat.S_ISREG(meta.st_mode) and meta.st_nlink==1,'CONFIG_FILE_TYPE_REFUSED')
  need(meta.st_size<=16384,'CONFIG_FILE_SIZE_LIMIT');chunks=[];count=0
  while True:
   block=os.read(fd,min(4096,16384-count+1));account_read(len(block))
   count+=len(block);config_bytes+=len(block)
   need(count<=16384 and config_bytes<=65536,'CONFIG_READ_LIMIT')
   if not block:break
   chunks.append(block)
  need(fingerprint(os.fstat(fd))==fingerprint(meta),'CONFIG_CHANGED')
  data=b''.join(chunks)
  row.update(content_bytes_read=len(data),file_sha256=hashlib.sha256(data).hexdigest(),
             stable_descriptor_before_after=True)
  return data
 finally:
  if fd is not None:os.close(fd)
def proc_read(path,role,cap):
 remember_object(path);fd=os.open(path,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
 row={'role':role,'bytes':0,'raw_saved':False};read_rows.append(row)
 try:
  chunks=[]
  while True:
   block=os.read(fd,min(4096,cap-row['bytes']+1));account_read(len(block));row['bytes']+=len(block)
   need(row['bytes']<=cap,'PROC_READ_LIMIT')
   if not block:return b''.join(chunks)
   chunks.append(block)
 finally:os.close(fd)
def proc_stat(pid):
 global proc_stat_reads
 proc_stat_reads+=1;need(proc_stat_reads<=2,'PROC_STAT_COUNT_LIMIT')
 raw=proc_read('/proc/'+str(pid)+'/stat','pid_stat_'+str(proc_stat_reads),4096)
 end=raw.rfind(b') ');need(end>=0,'PROC_STAT_FORMAT');fields=raw[end+2:].split()
 need(len(fields)>=20 and fields[19].isdigit(),'PROC_STAT_FORMAT');return int(fields[19])
def proc_environment(pid):
 raw=proc_read('/proc/'+str(pid)+'/environ','pid_environment',65536)
 need(not raw or raw.endswith(b'\0'),'ENVIRONMENT_INCOMPLETE')
 wanted={x.encode():x for x in ENV_KEYS};values={}
 for item in raw.split(b'\0'):
  if not item:continue
  key,sep,value=item.partition(b'=')
  if key not in wanted:continue
  need(sep and wanted[key] not in values and len(value)<=8192,'ENVIRONMENT_FORMAT')
  values[wanted[key]]=value.decode('utf-8','strict')
 return values
def parse_simple_env(data):
 values={}
 for line in data.decode('utf-8','strict').splitlines():
  trimmed=line.strip()
  if not trimmed or trimmed.startswith(('#',';')):continue
  key,sep,value=line.partition('=');key=key.strip()
  if key not in ENV_KEYS:continue
  need(sep and key not in values,'CONFIG_ASSIGNMENT_AMBIGUOUS');value=value.strip()
  need(len(value)<=8192 and not any(c in value for c in ('\\','`','$','\0')),'CONFIG_SYNTAX_UNSUPPORTED')
  if value[:1] in ("'",'"'):
   need(len(value)>=2 and value[-1:]==value[:1] and value[0] not in value[1:-1],'CONFIG_SYNTAX_UNSUPPORTED')
   value=value[1:-1]
  else:need(not any(c.isspace() or c in "#'\"" for c in value),'CONFIG_SYNTAX_UNSUPPORTED')
  values[key]=value
 return values
def safe_path_list(value):
 if not value:return []
 need(re.fullmatch(r'/[A-Za-z0-9_./@+\-]+(?: /[A-Za-z0-9_./@+\-]+)*',value) is not None,'UNIT_PATH_SYNTAX_UNSUPPORTED')
 return value.split(' ')
def env_file_paths(value):
 if not value:return []
 pattern=r'(/[A-Za-z0-9_./@+\-]+) \(ignore_errors=(?:yes|no)\)'
 matches=list(re.finditer(pattern,value))
 need(matches and ' '.join(m.group(0) for m in matches)==value,'ENVIRONMENT_FILES_SYNTAX_UNSUPPORTED')
 return [m.group(1) for m in matches]
def bounded_int(value,low,high):
 if not isinstance(value,str) or not re.fullmatch(r'[0-9]{1,20}',value):return None
 number=int(value);return number if low<=number<=high else None

def project_environment(v):
 p={'keys_present':[k for k in ENV_KEYS if k in v]};mode=v.get('HEPTA_IB_EXECUTION_MODE','')
 p['execution_mode']=mode if mode in ('','DISABLED','PAPER') else 'INVALID'
 for key,name in (('HEPTA_IB_PAPER_OBSERVATION_ONLY','observation_only'),('HEPTA_IB_PAPER_USER_SCOPE','user_scope')):
  s=v.get(key,'');p[name]=(s=='1') if s in ('','0','1') else 'INVALID'
 agent=v.get('HEPTA_IB_EXECUTION_GATEWAY_AGENT_ID','')
 p.update(gateway_agent_present=bool(agent),gateway_agent_canonical=re.fullmatch(r'[a-z][a-z0-9-]{0,31}',agent) is not None)
 domain=v.get('HEPTA_IB_EXECUTION_DOMAIN_ID','') or 'PAPER'
 p['domain_kind']='PAPER' if domain=='PAPER' else ('PAPER_SCOPED' if re.fullmatch(r'PAPER:[a-z][a-z0-9-]{0,31}',domain) else 'INVALID')
 p['domain_matches_agent']=domain=='PAPER' or domain=='PAPER:'+agent
 p.update(account_present=bool(v.get('HEPTA_IB_PAPER_ACCOUNT','')),account_outbound='omitted; no account value or hash')
 p['broker_client_id_valid']=bounded_int(v.get('HEPTA_IB_PAPER_CLIENT_ID',''),1,65535) is not None
 try:
  number=float(v.get('HEPTA_IB_PAPER_MAX_GROSS_POSITION',''));p['gross_limit_finite_positive']=math.isfinite(number) and number>0
 except (ValueError,OverflowError):p['gross_limit_finite_positive']=False
 p['gross_limit_outbound']='omitted'
 for key,name in (('HEPTA_EXECUTION_EXTERNAL_P1_CANARY_LMT_DAY','external_limit_day'),
                  ('HEPTA_EXECUTION_EXTERNAL_QUALIFICATION_LMT_DAY','qualification_limit_day')):
  val=v.get(key);p[name]='ABSENT' if val is None else (val if val in ('0','1') else 'INVALID')
 contracts=v.get('HEPTA_IB_PAPER_QUOTE_CONTRACTS','');parsed=[];valid=bool(contracts);seen=set()
 for i,rec in enumerate(contracts.split(';')):
  f=rec.split('|')
  if i>=64 or len(f)!=5:valid=False;break
  instrument,symbol,kind,exchange,currency=f
  ok=all(re.fullmatch(r'[A-Za-z0-9_.-]+',q) for q in f)
  ok=bool(ok and len(instrument)<=128 and len(symbol)<=64 and len(exchange)<=32 and len(currency)<=16
          and instrument==symbol+'.'+currency and instrument not in seen)
  crypto=f==['BTC.USD','BTC','CRYPTO','PAXOS','USD'];valid=valid and ok and (kind=='CASH' or crypto)
  seen.add(instrument)
  parsed.append({'instrument_alias':'I'+str(i+1),'security_type':kind if kind in ('CASH','CRYPTO') else 'OTHER',
                 'canonical_shape':ok,'known_crypto_shape':crypto})
 p.update(contract_projection_valid=bool(valid),contract_projection=parsed,projection_is_full_runtime_validation=False)
 defaults=(('HEPTA_OMS_REPLAY_MAX_BYTES',67108864,1073741824),('HEPTA_OMS_REPLAY_MAX_RECORDS',65536,1000000),
           ('HEPTA_OMS_REPLAY_MAX_RECORD_BYTES',262144,1048576))
 p['declared_replay_budgets']={}
 for key,default,cap in defaults:
  val=v.get(key);p['declared_replay_budgets'][key]={'from_default':val is None,'value':default if val is None else bounded_int(val,1,cap)}
 for key in ('STATE_DIRECTORY','CREDENTIALS_DIRECTORY'):p[key]={'present':bool(v.get(key)),'actual_path_outbound':False}
 return p

def state_metadata(role,path,magic=False):
 row={'role':role,'path_outbound':False,'content_bytes_read':0};result['files'].append(row)
 if not path:row.update(present=None,reason='CONFIG_PATH_UNRESOLVED');return
 fd=None
 try:
  fd,before=open_pinned(path,body=magic);row.update(present=True,metadata=public_metadata(before))
  need(stat.S_ISREG(before.st_mode),'STATE_FILE_TYPE_REFUSED')
  if magic:
   data=os.pread(fd,min(2,max(0,before.st_size)),0);account_read(len(data))
   need(len(data)==min(2,max(0,before.st_size)),'JOURNAL_MAGIC_SHORT_READ')
   result['operations']['journal_magic_bytes']+=len(data);row['content_bytes_read']=len(data)
   row['storage_format']='gzip_magic' if data==b'\x1f\x8b' else ('not_gzip_magic' if len(data)==2 else 'too_short_for_magic')
  row['stable_descriptor_before_after']=fingerprint(before)==fingerprint(os.fstat(fd))
  need(row['stable_descriptor_before_after'],'STATE_METADATA_CHANGED')
 except FileNotFoundError:row.update(present=False,reason='PATH_ABSENT')
 finally:
  if fd is not None:os.close(fd)

def read_service():
 args=['/usr/bin/systemctl','--user','show',UNIT,'--no-pager','--no-ask-password','--all']
 for p in PROPERTIES:args.extend(['-p',p])
 parsed={}
 for line in command_once('systemctl',args,8192).decode('utf-8','strict').splitlines():
  if not line:continue
  key,sep,value=line.partition('=');need(sep and key in PROPERTIES and key not in parsed,'UNIT_PROPERTY_FORMAT');parsed[key]=value
 need(set(parsed)==set(PROPERTIES),'UNIT_PROPERTY_INCOMPLETE')
 pid=bounded_int(parsed['MainPID'],0,2147483647);need(pid is not None,'MAIN_PID_INVALID')
 inv=parsed['InvocationID'];need(not inv or re.fullmatch(r'[0-9a-fA-F]{32}',inv),'INVOCATION_FORMAT')
 pub={'main_pid':pid,'invocation_id':inv,'exec_main_status':bounded_int(parsed['ExecMainStatus'],0,255),
      'exec_main_start_monotonic_us':bounded_int(parsed['ExecMainStartTimestampMonotonic'],0,2**64-1)}
 for k in ('ActiveState','SubState'):pub[k]=parsed[k] if re.fullmatch(r'[a-z-]{1,32}',parsed[k]) else 'INVALID'
 result['service']=pub;return parsed,pid

def read_logs(invocation):
 args=['/usr/bin/journalctl','--user','-u',UNIT,'-n','8','--no-pager','--output=json',
       '--output-fields=MESSAGE,__REALTIME_TIMESTAMP,_SYSTEMD_INVOCATION_ID,_SYSTEMD_USER_UNIT,_PID']
 lines=command_once('journalctl',args,16384).splitlines();need(len(lines)<=8,'JOURNAL_VIEW_COUNT_LIMIT')
 for i,line in enumerate(lines):
  obj=json.loads(line);need(isinstance(obj,dict),'JOURNAL_VIEW_FORMAT');message=obj.get('MESSAGE','')
  if isinstance(message,list):
   need(all(type(x) is int and 0<=x<=255 for x in message),'JOURNAL_MESSAGE_FORMAT')
   message=bytes(message).decode('utf-8','strict')
  need(isinstance(message,str),'JOURNAL_MESSAGE_FORMAT')
  codes=[c for c in KNOWN_REASONS if re.search(r'(?<![A-Z0-9_])'+c+r'(?![A-Z0-9_])',message)]
  inv=obj.get('_SYSTEMD_INVOCATION_ID','')
  result['journal_log_views'].append({'ordinal':i,'realtime_us':bounded_int(obj.get('__REALTIME_TIMESTAMP'),0,2**64-1),
    'pid':bounded_int(obj.get('_PID'),1,2147483647),'unit_matches_requested':obj.get('_SYSTEMD_USER_UNIT')==UNIT,
    'invocation_matches_service_snapshot':bool(invocation and inv==invocation),
    'has_comparable_invocation':bool(invocation and isinstance(inv,str) and re.fullmatch(r'[0-9a-fA-F]{32}',inv)),
    'known_reason_codes':codes,'unrecognized_message':not codes,'raw_message_outbound':False})

def execute_observation():
 parsed,pid=read_service();values=None
 if pid:
  before=proc_stat(pid);exe_path='/proc/'+str(pid)+'/exe';remember_object(exe_path)
  first_exe=os.readlink(exe_path);values=proc_environment(pid)
  after=proc_stat(pid);last_exe=os.readlink(exe_path)
  need(before==after and first_exe==last_exe,'PID_IDENTITY_CHANGED')
  result['process_binding']={'same_starttime_before_after':True,'same_exe_link_before_after':True,
   'starttime_ticks':before,'exe_matches_previous_observation':first_exe==EXPECTED_EXE,
   'actual_exe_path_outbound':False,'historical_failure_binding_claim':False}
  result['environment_binding']='actual_pid_snapshot'
 else:
  env_paths=env_file_paths(parsed['EnvironmentFiles']);need(env_paths==[ENV_FILE],'CONFIGURED_ENVIRONMENT_FILE_UNBOUND')
  fragment=safe_path_list(parsed['FragmentPath']);dropins=safe_path_list(parsed['DropInPaths'])
  need(len(fragment)==1,'UNIT_FRAGMENT_UNBOUND')
  paths=[('fragment',fragment[0])]+[('dropin_'+str(i),q) for i,q in enumerate(dropins)]+[('execution_environment',ENV_FILE)]
  need(len(paths)<=4 and len(set(q for _,q in paths))==len(paths),'CONFIG_FILE_COUNT_LIMIT')
  override=False
  for role,path in paths:
   data=config_bytes_once(path,role)
   if role=='execution_environment':values=parse_simple_env(data)
   else:
    text=data.decode('utf-8','strict')
    override=override or any(line.lstrip().startswith(('Environment=','PassEnvironment=','UnsetEnvironment=')) for line in text.splitlines())
  result['environment_binding']='configured_only'
  result['configured_scope']={'actual_pid_available':False,'unit_environment_directives_present':override,
    'full_systemd_environment_evaluation':False,'historical_failure_binding_claim':False}
 need(isinstance(values,dict),'ENVIRONMENT_UNRESOLVED')
 result['configuration_projection']=project_environment(values)
 state_dir=values.get('STATE_DIRECTORY','');cred_dir=values.get('CREDENTIALS_DIRECTORY','')
 if state_dir:path_parts(state_dir)
 if cred_dir:path_parts(cred_dir)
 state_metadata('hfx1_baseline',cred_dir+'/hepta-fx-cash-baseline' if cred_dir else '')
 state_metadata('hfxr1_restart',state_dir+'/ib-fx-cash-restart-attestation' if state_dir else '')
 state_metadata('oms_journal',state_dir+'/oms-journal.jsonl' if state_dir else '',magic=True)
 read_logs(parsed['InvocationID'])
 result['status']='METADATA_OBSERVATION_COMPLETE';result['invalid_branch_determined']=False
 result['observed_source_scope']='Manifest-declared source; original independent build receipt remains unavailable.'

def main():
 global protocol_sha,source_sha
 # Parent 3 CPU s + two children at 1 CPU s each: nominal hard partitions sum to 5.
 # Parent128MiB + at most one child128MiB, including the fork/preexec interval.
 resource.setrlimit(resource.RLIMIT_CPU,(3,3))
 resource.setrlimit(resource.RLIMIT_AS,(128*1024*1024,128*1024*1024))
 resource.setrlimit(resource.RLIMIT_NOFILE,(32,32));resource.setrlimit(resource.RLIMIT_FSIZE,(32768,32768))
 signal.signal(signal.SIGALRM,timeout_handler);signal.alarm(8);failed=False
 try:
  need(os.geteuid()==EXPECTED_UID,'EXECUTION_UID_MISMATCH')
  affinity=sorted(os.sched_getaffinity(0));need(bool(affinity),'AFFINITY_UNAVAILABLE')
  os.sched_setaffinity(0,{affinity[0]});need(os.sched_getaffinity(0)=={affinity[0]},'AFFINITY_BINDING_FAILED')
  need(os.getpriority(os.PRIO_PROCESS,0)>=15,'NICE_BINDING_FAILED')
  payload=sys.stdin.buffer.read(65537);need(len(payload)<=65536,'CONTROL_INPUT_LIMIT')
  control=json.loads(payload);protocol_text=control['protocol_text']
  protocol_sha=hashlib.sha256(protocol_text.encode()).hexdigest()
  need(protocol_sha==control['protocol_sha256'],'PROTOCOL_HASH_MISMATCH');protocol=json.loads(protocol_text)
  actual_source=sys.orig_argv[sys.orig_argv.index('-c')+1];source_sha=hashlib.sha256(actual_source.encode()).hexdigest()
  need(protocol['status']=='FROZEN_APPROVED_ONCE' and protocol['event']==EVENT,'PROTOCOL_NOT_APPROVED')
  need(source_sha==protocol['source_sha256']==control['source_sha256'],'SOURCE_HASH_MISMATCH')
  need(protocol['phase_b_authorized'] is False,'SCOPE_MISMATCH')
  result['protocol_sha256']=protocol_sha;result['source_sha256']=source_sha
  result['profile']={'python':sys.version,'uid':os.geteuid(),'affinity':sorted(os.sched_getaffinity(0)),
   'nice':os.getpriority(os.PRIO_PROCESS,0),'parent_cpu_hard_seconds':3,'each_direct_child_cpu_hard_seconds':1,
   'max_direct_children':2,'children_sequential':True,'parent_as_bytes':128*1024*1024,
   'each_child_as_bytes':128*1024*1024,'each_child_nproc_hard':1,'cgroup_actual_values_verified':False,
   'guard_start':'after standard-library imports; H supervisor covers full process'}
  emit({'kind':'EVENT_STARTED','event':EVENT,'source_sha256':source_sha,'protocol_sha256':protocol_sha,
        'observed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()})
  execute_observation();wall_guard();need(cpu_usage()['total_accounted_cpu_seconds']<=5.,'TOTAL_CPU_ACCEPTANCE_LIMIT')
 except Refusal as e:failed=True;result['failure_code']=e.code
 except PermissionError:failed=True;result['failure_code']='PERMISSION_REFUSED_NO_RELAXATION'
 except (FileNotFoundError,ProcessLookupError):failed=True;result['failure_code']='INPUT_OR_PID_DISAPPEARED'
 except UnicodeError:failed=True;result['failure_code']='UTF8_FORMAT_REFUSED'
 except OSError as e:
  failed=True;result['failure_code']='OS_ERROR';result['os_errno']=int(e.errno) if e.errno is not None else None
 except BaseException:failed=True;result['failure_code']='UNEXPECTED_EXCEPTION_REDACTED'
 finally:
  result['status']='FAILED' if failed else result['status'];result['commands']=command_rows;result['proc_reads']=read_rows
  result['counters']={'target_content_bytes_read':content_read,'distinct_metadata_targets':len(meta_objects),
   'component_opens':component_opens,'config_files_read_attempts':config_reads,'config_content_bytes':config_bytes,
   'proc_stat_reads':proc_stat_reads,'program_created_files':0,'raw_private_data_saved':False}
  result['resources_snapshot_before_final_serialization']=cpu_usage()
  result['python_guarded_wall_seconds_before_final_serialization']=time.monotonic()-guard_start
  result['requires_original_durable_exit0']=True
  try:
   emit({'kind':'RESULT','result':result});wall_guard()
   need(cpu_usage()['total_accounted_cpu_seconds']<=5.,'TOTAL_CPU_ACCEPTANCE_LIMIT')
   emit({'kind':'TERMINAL','event':EVENT,'passed':not failed,'stdout_bytes_before_terminal':written,
     'accounted_cpu_before_terminal':cpu_usage(),'guarded_wall_before_terminal':time.monotonic()-guard_start,
     'no_raw_stdout_stderr_exported_from_subcommands':True})
   wall_guard()
  except BaseException:failed=True
 return 1 if failed else 0

if __name__=='__main__':
 try:exit_code=main()
 except BaseException:
  # Covers failures in limit setup before main's inner handler; no exception text.
  try:sys.stdout.write('{"kind":"PRECHECK_FAILED","failure_code":"EARLY_FAILURE_REDACTED"}\n');sys.stdout.flush()
  except BaseException:pass
  exit_code=1
 sys.exit(exit_code)
