"""DRAFT: fixed known configuration-reference metadata only; no body reads."""
import datetime, hashlib, json, os, re, resource, selectors, signal, stat, subprocess, sys, time
EVENT="wsp0b80-pocket4-configrefs-meta-v1"
UNIT="heptatrader-execution.service"
ENV_FILE="/home/alex/.config/heptatrader/execution.env"
EXPECTED_SEED_SHA="602414fc516edca3adb34895bcc558363df7b38a7c65f605f47a1c6f2d63fed4"
PROPERTIES=("MainPID","ActiveState","SubState","InvocationID","ExecMainStatus","FragmentPath","DropInPaths","EnvironmentFiles")
RAW_LIMIT,STDOUT_LIMIT,GUARD_SECONDS=8193,16384,6.0
guard_start=time.monotonic()
written=content_read=component_opens=0
meta_objects,command_rows=set(),[]
result={"schema":"wsp.pocket4.configrefs-meta.result.v1","event":EVENT,"status":"STARTING","files":[],
 "body_bytes_read":0,"proc_reads":0,"journalctl_calls":0,"HFX_OMS_opens":0,
 "production_writes":0,"broker_requests":0,"model_calls":0,"new_A_executions":0,
 "reference_binding":"unresolved","phase_b_parser_authorized":False}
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
 need(len(b)<=16384 and written+len(b)<=STDOUT_LIMIT,"SANITIZED_OUTPUT_LIMIT")
 sys.stdout.buffer.write(b);sys.stdout.buffer.flush();written+=len(b)

def child_limits():
 # One fixed pager-free command. For uid1000, NPROC1 prevents descendants.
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
 meta_objects.add(path);need(len(meta_objects)<=8,'METADATA_OBJECT_LIMIT')

def open_pinned(path):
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
  flags|=os.O_PATH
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

def observe_references(seed):
 refs=seed['references']
 need(isinstance(refs,list) and len(refs)==8,'SEED_REFERENCE_COUNT')
 need([x['role'] for x in refs]==['fragment']+['dropin_'+str(i) for i in range(6)]+['execution_environment'],
      'SEED_REFERENCE_ROLES')
 expected=[x['path'] for x in refs]
 need(len(set(expected))==8 and expected[-1]==ENV_FILE,'SEED_REFERENCE_IDENTITY')
 for path in expected:path_parts(path)
 args=['/usr/bin/systemctl','--user','show',UNIT,'--no-pager','--no-ask-password','--all']
 for prop in PROPERTIES:args.extend(['-p',prop])
 raw=command_once('systemctl',args,8192)
 props={}
 for line in raw.decode('utf-8','strict').splitlines():
  if not line:continue
  key,sep,value=line.partition('=')
  need(sep and key in PROPERTIES and key not in props,'UNIT_PROPERTY_FORMAT');props[key]=value
 need(set(props)==set(PROPERTIES),'UNIT_PROPERTY_INCOMPLETE')
 pid=bounded_int(props['MainPID'],0,2147483647);need(pid is not None,'MAIN_PID_FORMAT')
 inv=props['InvocationID'];need(not inv or re.fullmatch(r'[0-9a-fA-F]{32}',inv),'INVOCATION_FORMAT')
 result['service']={'main_pid':pid,'invocation_id':inv,
  'exec_main_status':bounded_int(props['ExecMainStatus'],0,255),
  'ActiveState':props['ActiveState'] if re.fullmatch(r'[a-z-]{1,32}',props['ActiveState']) else 'INVALID',
  'SubState':props['SubState'] if re.fullmatch(r'[a-z-]{1,32}',props['SubState']) else 'INVALID'}
 fragment=safe_path_list(props['FragmentPath']);dropins=safe_path_list(props['DropInPaths'])
 envs=env_file_paths(props['EnvironmentFiles']);actual=fragment+dropins+envs
 result['reference_projection']={'fragment_count':len(fragment),'dropin_count':len(dropins),
  'environment_file_count':len(envs),'total_count':len(actual),'unique_count':len(set(actual)),
  'has_duplicate_path':len(actual)!=len(set(actual)),
  'same_ordered_references_as_seed':actual==expected,
  'same_reference_set_as_seed':set(actual)==set(expected),
  'per_known_reference_multiplicity':[actual.count(path) for path in expected],
  'unknown_reference_count':sum(path not in set(expected) for path in actual),
  'unknown_path_values_exported':False}
 need(actual==expected,'REFERENCE_LIST_CHANGED_OR_UNBOUND')
 result['reference_binding']='one_current_systemctl_snapshot_matches_frozen_historical_seed'
 descriptors=[]
 try:
  for item in refs:
   wall_guard();row={'role':item['role'],'body_bytes_read':0,'path_exported':False}
   result['files'].append(row)
   try:
    fd,meta=open_pinned(item['path']);descriptors.append((fd,meta,row))
    row['before']=public_metadata(meta)
    need(stat.S_ISREG(meta.st_mode),'CONFIG_REFERENCE_NOT_REGULAR')
   except FileNotFoundError:
    row['present']=False;row['reason']='PATH_ABSENT';raise Refusal('CONFIG_REFERENCE_ABSENT')
   row['present']=True
  for fd,before,row in descriptors:
   after=os.fstat(fd);row['after']=public_metadata(after)
   row['descriptor_metadata_stable']=fingerprint(before)==fingerprint(after)
   need(row['descriptor_metadata_stable'],'DESCRIPTOR_METADATA_CHANGED')
  result['status']='REFERENCE_METADATA_COMPLETE'
  result['limitations']=[
   'No config body or effective environment evaluation.',
   'One systemctl observation only; references may change after it.',
   'Open-descriptor identity stability is not path stability or an atomic multi-file snapshot.',
   'This event cannot identify the old catchup INVALID branch or recover the service.',
   'Original A remains FAILED; no original A repetition.']
 finally:
  for fd,_,_ in descriptors:os.close(fd)

def main():
 resource.setrlimit(resource.RLIMIT_CPU,(2,2))
 resource.setrlimit(resource.RLIMIT_AS,(128*1024*1024,128*1024*1024))
 resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
 resource.setrlimit(resource.RLIMIT_FSIZE,(16384,16384))
 resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 signal.signal(signal.SIGALRM,timeout_handler);signal.alarm(6)
 failed=False;source_sha=protocol_sha=None
 try:
  need(os.getuid()==1000,'UNEXPECTED_UID')
  os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});need(os.nice(0)>=15,'NICE_REQUIREMENT')
  result['observed_profile']={'python':sys.version,'uid':os.getuid(),
   'affinity':sorted(os.sched_getaffinity(0)),'nice':os.nice(0),
   'parent_as_bytes':134217728,'child_as_bytes':134217728,
   'parent_cpu_hard_seconds':2,'child_cpu_hard_seconds':1,'max_direct_children':1}
  control_raw=sys.stdin.buffer.read(32769);need(len(control_raw)<=32768,'CONTROL_INPUT_LIMIT')
  control=json.loads(control_raw);protocol_raw=control['protocol_text'].encode('utf-8')
  protocol_sha=hashlib.sha256(protocol_raw).hexdigest();need(protocol_sha==control['protocol_sha256'],'PROTOCOL_PIN')
  protocol=json.loads(protocol_raw)
  need(protocol['status']=='FROZEN_APPROVED_ONCE' and protocol['event']==EVENT,'PROTOCOL_STATE')
  need(sys.orig_argv.count('-c')==1,'SOURCE_ARGV_BINDING')
  code_index=sys.orig_argv.index('-c')
  need(len(sys.orig_argv)==code_index+2,'SOURCE_ARGV_BINDING')
  actual_source=sys.orig_argv[code_index+1].encode('utf-8')
  source_sha=hashlib.sha256(actual_source).hexdigest()
  need(source_sha==control['source_sha256']==protocol['source_sha256'] and
       len(actual_source)==protocol['source_bytes'],'SOURCE_PIN')
  seed_raw=control['seed_text'].encode('utf-8')
  need(hashlib.sha256(seed_raw).hexdigest()==EXPECTED_SEED_SHA==protocol['seed_sha256'],'SEED_PIN')
  need(len(seed_raw)==protocol['seed_bytes'],'SEED_LENGTH')
  seed=json.loads(seed_raw)
  emit({'kind':'EVENT_STARTED','event':EVENT,'observed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'source_sha256':source_sha,'protocol_sha256':protocol_sha,'seed_sha256':EXPECTED_SEED_SHA})
  observe_references(seed)
  wall_guard();need(cpu_usage()['total_accounted_cpu_seconds']<=3,'ACCOUNTED_CPU_LIMIT')
 except Refusal as e:failed=True;result['failure_code']=e.code
 except PermissionError:failed=True;result['failure_code']='PERMISSION_REFUSED'
 except UnicodeError:failed=True;result['failure_code']='UTF8_FORMAT_REFUSED'
 except OSError as e:failed=True;result['failure_code']='OS_ERROR';result['errno']=e.errno
 except BaseException:failed=True;result['failure_code']='UNEXPECTED_EXCEPTION_REDACTED'
 result.update(status='FAILED' if failed else result['status'],source_sha256=source_sha,
  protocol_sha256=protocol_sha,seed_sha256=EXPECTED_SEED_SHA,commands=command_rows,
  captured_systemctl_bytes=content_read,component_opens=component_opens,metadata_targets=len(meta_objects),
  resource_snapshot_before_final_serialization=cpu_usage(),
  guarded_wall_before_final_serialization=time.monotonic()-guard_start,
  cgroup_actual_verified=False,requires_original_durable_exit0=True)
 emit({'kind':'RESULT','result':result})
 if not failed:
  wall_guard();need(cpu_usage()['total_accounted_cpu_seconds']<=3,'FINAL_ACCOUNTED_CPU_LIMIT')
 emit({'kind':'TERMINAL','event':EVENT,'passed':not failed,
  'cpu_before_terminal':cpu_usage(),'guarded_wall_before_terminal':time.monotonic()-guard_start,
  'raw_command_output_exported':False})
 if not failed:
  wall_guard();need(cpu_usage()['total_accounted_cpu_seconds']<=3,'POST_TERMINAL_ACCOUNTED_CPU_LIMIT')
 raise SystemExit(1 if failed else 0)

if __name__=='__main__':
 try:main()
 except SystemExit:raise
 except BaseException:
  try:emit({'kind':'PRECHECK_OR_FINALIZATION_FAILED','event':EVENT,'passed':False,'error':'FIXED_CODE_ONLY'})
  except BaseException:pass
  raise SystemExit(1)
