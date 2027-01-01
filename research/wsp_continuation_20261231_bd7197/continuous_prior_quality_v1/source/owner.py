"""Single-use owner with retained leader identity, final PGID kill and bounded packaging."""
import time
ENTRY=time.monotonic()
import signal,resource
def early_alarm(*_):raise TimeoutError('OWNER_EARLY_DEADLINE')
signal.signal(signal.SIGALRM,early_alarm);signal.signal(signal.SIGTERM,early_alarm)
signal.setitimer(signal.ITIMER_REAL,max(.001,ENTRY+390-time.monotonic()))
resource.setrlimit(resource.RLIMIT_CPU,(20,334))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
from pathlib import Path
import hashlib,json,os,subprocess,sys,traceback,types,zipfile
def sha(b):return hashlib.sha256(b).hexdigest()
def file_sha(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as f:
  while block:=f.read(1048576):h.update(block)
 return h.hexdigest()
def canon(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def need(v,m):
 if not v:raise ValueError(m)
def save(path,obj,exclusive=False):
 raw=canon(obj)
 if exclusive:
  with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
 else:
  tmp=path.with_suffix(path.suffix+'.pending')
  with tmp.open('wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
  os.replace(tmp,path)
 fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
 return {'bytes':len(raw),'sha256':sha(raw)}
def recheck(freeze):
 n=0;total=0
 for d in freeze['bound_files']:
  p=Path(d['path']);need(p.resolve()==p and not p.is_symlink() and p.is_file(),'BOUND_PATH')
  h=hashlib.sha256();size=0
  with p.open('rb') as stream:
   while block:=stream.read(1048576):h.update(block);size+=len(block)
  need(size==d['bytes'] and h.hexdigest()==d['sha256'],'BOUND_FILE_CHANGED:'+str(p));n+=1;total+=size
 return {'files':n,'bytes':total,'hash_match':True}
def limits(work):
 raw=Path('/proc/self/cgroup').read_text()
 relative=next(x.split(':',2)[2] for x in raw.splitlines() if x.startswith('0::'))
 c=Path('/sys/fs/cgroup')/relative.lstrip('/')
 memory=(c/'memory.max').read_text().strip();cpu=(c/'cpu.max').read_text().strip().split()
 need(memory.isdigit() and int(memory)<=1073741824,'ACTUAL_CGROUP_MEMORY_BOUND')
 need(len(cpu)==2 and cpu[0].isdigit() and cpu[1].isdigit() and 0<int(cpu[0])<=int(cpu[1]),'ACTUAL_CGROUP_ONE_CPU_QUOTA')
 nice=os.nice(0);need(nice>=15,'ACTUAL_NICE_NOT_LOWER_PRIORITY')
 disk=os.statvfs(work);free=disk.f_bavail*disk.f_frsize;need(free>=536870912,'OUTPUT_STORAGE_ADMISSION')
 return {'path':str(c),'memory_max':memory,'cpu_max':cpu,'nice':nice,'available_disk_bytes':free,'read_only_check':True}
def main():
 work=Path(sys.argv[1]).resolve();out=work/'actual_once'
 freeze_raw=(work/'SOURCE_FREEZE.json').read_bytes();freeze=json.loads(freeze_raw);freeze_sha=sha(freeze_raw)
 src=Path(freeze['source_root']);c=json.loads((src/'PROTOCOL.json').read_bytes())
 need(c['resources']['science_owner_deadline_seconds']==360 and c['resources']['owner_total_deadline_seconds']==390 and c['resources']['packaging_window_seconds']==30,'FIXED_OWNER_DEADLINES')
 deadline=ENTRY+360;worker_deadline=ENTRY+355;total_deadline=ENTRY+390
 review_raw=(work/'INDEPENDENT_SOURCE_REVIEW.json').read_bytes();review=json.loads(review_raw)
 need(review.get('review_pass') is True and review.get('source_freeze_sha256')==freeze_sha,'INDEPENDENT_REVIEW_BOUND')
 need(not out.exists() and not (work/'SCIENCE_INTENT.json').exists(),'ORIGINAL_IDENTITY_ALREADY_ATTEMPTED')
 need(signal.getsignal(signal.SIGCHLD)==signal.SIG_DFL,'NO_IMPLICIT_REAPER')
 need(sys.flags.isolated==1 and sys.version==freeze['environment']['python'] and sys.path==freeze['environment']['sys_path'],'OWNER_ISOLATED_RUNTIME_IDENTITY')
 bindings={d['path']:d for d in freeze['bound_files']}
 group_path=src/'owned_group.py';group_bytes=group_path.read_bytes();d=bindings[str(group_path)]
 need(len(group_bytes)==d['bytes'] and sha(group_bytes)==d['sha256'],'OWNED_GROUP_FROZEN_SOURCE')
 group=types.ModuleType('frozen_owned_group');exec(compile(group_bytes,str(group_path),'exec'),group.__dict__)
 requested_argv=[sys.executable,'-I','-B',str(src/'worker.py'),'--freeze',str(work/'SOURCE_FREEZE.json'),'--freeze-sha256',freeze_sha,'--output',str(out/'science')]
 exact_child_env={'PATH':os.defpath,'LANG':'C.UTF-8','LC_ALL':'C.UTF-8','PYTHONPATH':freeze['environment']['pythonpath'],'PYTHONDONTWRITEBYTECODE':'1','PYTHONNOUSERSITE':'1','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1','VECLIB_MAXIMUM_THREADS':'1','HF_HUB_OFFLINE':'1','TRANSFORMERS_OFFLINE':'1','USE_TF':'0','TOKENIZERS_PARALLELISM':'false','BLIS_NUM_THREADS':'1','CONTINUOUS_QUALITY_ABSOLUTE_DEADLINE':repr(worker_deadline)}
 intent={'schema':'hepta.continuous-prior-quality.single-use-science-intent.v2','source_freeze_sha256':freeze_sha,'review_sha256':sha(review_raw),'entry_monotonic':ENTRY,'owner_science_deadline':deadline,'worker_absolute_deadline':worker_deadline,'owner_total_hard_deadline':total_deadline,'argv':requested_argv,'child_environment':exact_child_env,'original_aliases_not_replayed':True,'production_authority':False}
 save(work/'SCIENCE_INTENT.json',intent,exclusive=True);out.mkdir(mode=0o700)
 p=None;code=None;error=None;before=None;after=None;actual_limits=None
 t={'cleanup_attempted':False,'cleanup_confirmed':False,'term_group_attempts':0,'term_group_delivered':0,'final_kill_group_attempts':0,'final_kill_group_delivered':0,'direct_kill_requests':0,'process_return_observations':0,'child_reaped':False,'returncode':None,'timeout':False,'external_sigterm_observed':False}
 def alarm(sig,frame):
  t['timeout']=True
  if sig==signal.SIGTERM:t['external_sigterm_observed']=True
  raise TimeoutError('OWNER_ABSOLUTE_DEADLINE_OR_CANCELLATION')
 signal.signal(signal.SIGTERM,alarm);signal.signal(signal.SIGALRM,alarm)
 signal.setitimer(signal.ITIMER_REAL,max(.001,deadline-time.monotonic()))
 try:
  actual_limits=limits(work);before=recheck(freeze)
  need(time.monotonic()<worker_deadline,'NO_TIME_AFTER_ADMISSION')
  def child_setup():
   signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGTERM})
   signal.setitimer(signal.ITIMER_REAL,0)
  with (out/'worker.stdout').open('xb') as stdout,(out/'worker.stderr').open('xb') as stderr:
   try:
    blocked=signal.pthread_sigmask(signal.SIG_BLOCK,{signal.SIGALRM,signal.SIGTERM})
    try:
     p=subprocess.Popen(requested_argv,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,env=exact_child_env,cwd=work,start_new_session=True,preexec_fn=child_setup)
     save(out/'WORKER_IDENTITY.json',{'pid':p.pid,'pgid':p.pid,'argv':requested_argv,'started_monotonic':time.monotonic(),'worker_deadline':worker_deadline,'owner_science_deadline':deadline},exclusive=True)
     resource.setrlimit(resource.RLIMIT_CPU,(20,20))
     resource.setrlimit(resource.RLIMIT_AS,(67108864,67108864))
    finally:signal.pthread_sigmask(signal.SIG_SETMASK,blocked)
    while True:
     need(time.monotonic()<worker_deadline,'WORKER_ABSOLUTE_DEADLINE')
     need(os.fstat(stdout.fileno()).st_size<=1048576 and os.fstat(stderr.fileno()).st_size<=1048576,'CHILD_LOG_BOUNDS')
     info=group.observe(p)
     if group.exited(info):
      t['unreaped_terminal_observation']={'si_code':info.si_code,'si_status':info.si_status}
      break
     time.sleep(min(.005,max(.001,worker_deadline-time.monotonic())))
   finally:
    signal.setitimer(signal.ITIMER_REAL,max(.001,deadline-time.monotonic()))
    try:
     if p is not None:group.cleanup_owned(p,deadline,t)
    finally:
     stdout.flush();stderr.flush();os.fsync(stdout.fileno());os.fsync(stderr.fileno())
     need(os.fstat(stdout.fileno()).st_size<=1048576 and os.fstat(stderr.fileno()).st_size<=1048576,'FINAL_CHILD_LOG_BOUNDS')
  code=t['returncode'];need(t['child_reaped'] and t['cleanup_confirmed'],'OWNED_GROUP_CLEANUP_CONFIRMED')
  after=recheck(freeze);need(time.monotonic()<deadline,'SCIENCE_PLUS_CLEANUP_AND_RECHECK_BUDGET')
 except BaseException as exc:
  error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
  code=t['returncode']
 finally:
  t['host_emergency_cleanup_required']=bool(p is not None and not t['child_reaped'])
 science_elapsed=time.monotonic()-ENTRY
 # All numerical group authority is consumed before packaging. Packaging has its own
 # finite hard stop and cannot convert science timeout/failure into success.
 packaging_deadline=min(total_deadline,time.monotonic()+30.)
 def packaging_hard_stop(sig,frame):os._exit(124 if sig==signal.SIGALRM else 143)
 signal.signal(signal.SIGALRM,packaging_hard_stop);signal.signal(signal.SIGTERM,packaging_hard_stop)
 need(time.monotonic()<packaging_deadline,'NO_PACKAGING_TIME')
 signal.setitimer(signal.ITIMER_REAL,packaging_deadline-time.monotonic())
 terminal={'schema':'hepta.continuous-prior-quality.actual-execution.v2','status':'COMPLETED' if code==0 and error is None and not t['timeout'] and t['cleanup_confirmed'] and science_elapsed<360 else 'FAILED','returncode':code,'error':error,'timed_out':t['timeout'],'owner_wall_seconds_including_admission_spawn_import_cleanup':science_elapsed,'owner_absolute_deadline':deadline,'worker_absolute_deadline':worker_deadline,'packaging_absolute_deadline':packaging_deadline,'owner_total_hard_deadline':total_deadline,'cleanup':t,'actual_cgroup_limits':actual_limits,'inputs_before':before,'inputs_after':after,'source_freeze_sha256':freeze_sha,'independent_source_review_sha256':sha(review_raw),'old_numeric_360_protocol':'UNCHANGED_CLOSED_FAILED_NOT_EXTENDED','model_or_trading_adoption':False,'generalization_claim':False,'continuous_exact_64_step_reference_bound_claimed':False,'host_outer_timeout_not_a_child_group_cleanup_proof':True}
 save(out/'ACTUAL_EXECUTION.json',terminal,exclusive=True)
 files=[]
 for f in sorted(out.rglob('*')):
  if f.is_file():
   files.append({'path':f.relative_to(out).as_posix(),'bytes':f.stat().st_size,'sha256':file_sha(f)})
 need(sum(d['bytes'] for d in files)<=c['resources']['output_max_bytes'],'OUTPUT_BUDGET')
 save(out/'ARTIFACT_MANIFEST.json',{'schema':'hepta.continuous-prior-quality.synthetic-artifacts.v1','files':files,'contains_new_synthetic_observations':True,'private_checkpoint_or_market_rows':False},exclusive=True)
 archive=work/'CONTINUOUS_PRIOR_QUALITY_V1.zip'
 with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_STORED) as z:
  for f in sorted(out.rglob('*')):
   if f.is_file():z.write(f,'actual_once/'+f.relative_to(out).as_posix())
  for f in (work/'SOURCE_FREEZE.json',work/'INDEPENDENT_SOURCE_REVIEW.json',work/'SCIENCE_INTENT.json'):z.write(f,f.name)
  for f in sorted(src.rglob('*')):
   if f.is_file():z.write(f,'source/'+f.relative_to(src).as_posix())
 with archive.open('rb') as stream:os.fsync(stream.fileno())
 a_bytes=archive.stat().st_size;a_sha=file_sha(archive)
 need(a_bytes<=c['resources']['archive_max_bytes'],'ARCHIVE_QUOTA')
 working_bytes=sum(f.stat().st_size for f in out.rglob('*') if f.is_file())
 need(working_bytes+a_bytes<=c['resources']['peak_working_and_archive_bytes'],'WORKING_AND_ARCHIVE_PEAK')
 with zipfile.ZipFile(archive) as z:
  need(z.testzip() is None,'ARCHIVE_CRC')
  for d in files:
   with z.open('actual_once/'+d['path']) as f:
    h=hashlib.sha256();size=0
    while block:=f.read(1048576):h.update(block);size+=len(block)
   need(size==d['bytes'] and h.hexdigest()==d['sha256'],'ARCHIVE_MEMBER_ORIGINAL_BYTES')
 receipt={'schema':'hepta.continuous-prior-quality.owner-terminal.v2','status':terminal['status'],'process_exit_code':0 if terminal['status']=='COMPLETED' else 1,'actual_execution':terminal,'archive':{'path':str(archive),'bytes':a_bytes,'sha256':a_sha},'owner_total_wall_before_terminal_fsync':time.monotonic()-ENTRY,'packaging_hard_deadline':packaging_deadline,'external_H_terminal_still_required':True}
 save(work/'OWNER_TERMINAL.json',receipt,exclusive=True)
 elapsed=time.monotonic()-ENTRY
 need(elapsed<390 and time.monotonic()<packaging_deadline,'OWNER_TOTAL_INCLUDING_FINAL_FSYNC')
 signal.setitimer(signal.ITIMER_REAL,0)
 print(json.dumps({'owner_terminal':receipt,'owner_total_wall_including_final_fsync':elapsed},sort_keys=True),flush=True)
 return receipt['process_exit_code']
if __name__=='__main__':sys.exit(main())
