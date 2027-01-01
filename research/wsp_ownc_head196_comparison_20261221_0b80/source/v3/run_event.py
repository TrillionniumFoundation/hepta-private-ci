"""Two precreated gated children; one reviewed event, no automatic rerun."""
from pathlib import Path
import json,os,resource,signal,subprocess,sys,time,traceback
from event_io import need,pin,read,json_read,jb
from bounded_io import Writer
from resource_contract import TOTAL_CAPS,PHASE_CAPS,FILE_BYTES,CONTROLLER_BYTES,LOG_BYTES,ALLOCATED_OUTPUT_BYTES,NOMINAL_CPU_HARD_SUM
PHASES=('applied','evaluation')

def total_cpu():
 u=resource.getrusage(resource.RUSAGE_CHILDREN)
 return time.process_time()+u.ru_utime+u.ru_stime

def output_bytes(root):
 lock=root/'EXECUTE_ONCE.lock'
 return (lock.stat().st_size if lock.exists() else 0)+sum(p.stat().st_size for name in (*PHASES,'execution') for p in (root/name).rglob('*') if p.is_file())

def process_cpu(pid):
 try:
  fields=Path('/proc',str(pid),'stat').read_text().rsplit(')',1)[1].split()
  return (int(fields[11])+int(fields[12]))/os.sysconf('SC_CLK_TCK')
 except FileNotFoundError:return 0.

def gpu_fds(pid):
 found=[]
 try:entries=list(Path('/proc',str(pid),'fd').iterdir())
 except FileNotFoundError:return found
 for fd in entries:
  try:target=os.readlink(fd)
  except FileNotFoundError:continue
  if target=='/dev/kfd' or target.startswith(('/dev/dri/','/dev/nvidia','/dev/accel/')):found.append(dict(fd=fd.name,path=target))
 return found

def child_limits(phase):
 c=PHASE_CAPS[phase]
 resource.setrlimit(resource.RLIMIT_CPU,(c['CPU_soft_seconds'],c['CPU_hard_seconds']))
 resource.setrlimit(resource.RLIMIT_AS,(TOTAL_CAPS['memory_bytes'],)*2)
 resource.setrlimit(resource.RLIMIT_FSIZE,(FILE_BYTES,FILE_BYTES))
 signal.signal(signal.SIGXCPU,signal.SIG_DFL);signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGXCPU})

def observe_group(children):
 records={};pids={'controller':os.getpid(),**{name:x['process'].pid for name,x in children.items()}}
 for name,pid in pids.items():
  base=Path('/proc',str(pid));lines=[x.split(':',2) for x in (base/'cgroup').read_text().splitlines()]
  need(len(lines)==1 and lines[0][:2]==['0',''],'actual cgroup v2')
  group=lines[0][2];path=Path('/sys/fs/cgroup')/group.lstrip('/')
  maximum=(path/'memory.max').read_text().strip();quota=(path/'cpu.max').read_text().strip()
  need(maximum==str(TOTAL_CAPS['memory_bytes']) and quota=='100000 100000','actual H memory/CPU group limits')
  records[name]=dict(pid=pid,cgroup=group,memory_max=maximum,cpu_max=quota,
   memory_current_snapshot=(path/'memory.current').read_text().strip(),
   limits=[line for line in (base/'limits').read_text().splitlines() if line.startswith(('Max cpu time','Max file size','Max address space'))])
 need(len({v['cgroup'] for v in records.values()})==1,'controller and two children share H MemoryMax')
 return records

def main(root,protocol_sha):
 entered=time.monotonic();root=Path(root).resolve();raw=read(root/'PROTOCOL.json');p=json.loads(raw)
 need(pin(raw)['sha256']==protocol_sha,'reviewed protocol')
 need(p['schema']=='hepta.own-c-head196.continuation-protocol.v3' and p['event_root']==str(root),'fixed root/schema')
 need(p['total_caps']==TOTAL_CAPS and p['stage_caps']==PHASE_CAPS,'fixed resource contract')
 fd=os.open(root/'EXECUTE_ONCE.lock',os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
 os.write(fd,protocol_sha.encode());os.fsync(fd);os.close(fd)
 out=Writer(root/'execution',cap=CONTROLLER_BYTES);out.bytes=len(protocol_sha.encode())
 children={};stages=[];logs=[]
 result=dict(schema='hepta.own-c-head196.continuation-event-result.v3',completed=False,source_protocol_sha256=protocol_sha,
  stages=stages,no_automatic_retry=True,full_Actor_calls=0,new_worlds=0,teacher_maxDP=0,new_fit_steps=0,
  parameter_adoption=False,production_NDU_qualified=False,hard_CPU_nominal_sum=NOMINAL_CPU_HARD_SUM,
  allocated_output_bytes=ALLOCATED_OUTPUT_BYTES)
 def input_verify():
  for name,identity in (p['source_files']|p['metadata_files']).items():read(root/name,identity)
  for name,identity in json_read(root/'INPUT_MANIFEST.json')['inputs'].items():read(root/name,identity)
 def check():need(time.monotonic()-entered<890,'controller wall reserve')
 def alarm(signum,frame):raise TimeoutError('controller wall or termination signal')
 try:
  signal.signal(signal.SIGXCPU,signal.SIG_DFL);signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGXCPU})
  resource.setrlimit(resource.RLIMIT_CPU,(30,300))
  resource.setrlimit(resource.RLIMIT_AS,(TOTAL_CAPS['memory_bytes'],)*2)
  resource.setrlimit(resource.RLIMIT_FSIZE,(FILE_BYTES,FILE_BYTES))
  signal.signal(signal.SIGALRM,alarm);signal.alarm(TOTAL_CAPS['wall_seconds'])
  signal.signal(signal.SIGTERM,alarm);signal.signal(signal.SIGINT,alarm)
  need(os.nice(0)>=15,'nice15 or greater');affinity=sorted(os.sched_getaffinity(0));need(affinity,'available CPU')
  os.sched_setaffinity(0,{affinity[0]})
  keys=('BLIS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS')
  need(all(os.environ.get(k)=='1' for k in keys),'frozen single-thread environment')
  input_verify()
  fit_binding=p['fit_binding'];fit_seal=json_read(root/'fit/SEALED_PARAMETERS.json')
  need(json_read(root/'fit/RESULT.json')['completed'] and pin(read(root/'fit/SEALED_PARAMETERS.json'))==fit_binding['parameters_seal'],'immutable original successful fit')
  need(fit_seal['source_protocol_sha256']==fit_binding['original_protocol_sha256'],'no refit or parameter change')
  fs=os.statvfs(root);storage=dict(device=os.stat(root).st_dev,free_bytes=fs.f_bavail*fs.f_frsize,free_inodes=fs.f_favail,
   scope='observed preflight, not reserved storage against other writers')
  need(str(root)=='/home/qian-qi/wsp0b80-ownc-head196-continuation-v3' and os.stat(root).st_dev!=os.stat('/tmp').st_dev,'isolated home output filesystem')
  need(storage['free_bytes']>=10*1024**3 and storage['free_inodes']>=50000,'home storage and inode preflight')
  out.json('STORAGE_PREFLIGHT.json',storage)
  need(all(not (root/phase).exists() for phase in PHASES),'no previous scientific stage')
  out.json('RUN_START.json',dict(source_protocol_sha256=protocol_sha,python=sys.version,executable=sys.executable,
   original_fit_binding=fit_binding,old_application_terminal_profile_available=False,new_fit_steps=0,
   affinity=sorted(os.sched_getaffinity(0)),total_caps=TOTAL_CAPS,stage_caps=PHASE_CAPS,
   two_children_precreated_and_stdin_gated=True,scientific_phases_strictly_sequential=True,
   independent_evaluation_payloads_opened=0,thread_environment={k:os.environ[k] for k in keys}))
  for phase in PHASES:
   argv=[sys.executable,'-B',str(root/'child_entry.py'),phase,str(root),protocol_sha]
   with (out.root/(phase+'.stdout')).open('xb') as stdout,(out.root/(phase+'.stderr')).open('xb') as stderr:
    proc=subprocess.Popen(argv,cwd=root,env=os.environ.copy(),stdin=subprocess.PIPE,stdout=stdout,stderr=stderr,
     preexec_fn=lambda phase=phase:child_limits(phase))
   children[phase]=dict(process=proc,argv=argv,created=time.monotonic())
  resource.setrlimit(resource.RLIMIT_CPU,(30,32))
  need(resource.getrlimit(resource.RLIMIT_CPU)==(30,32),'controller hard32 after all forks')
  out.json('RESOURCE_PARTITIONS_ACTIVE.json',dict(controller_CPU_limit=[30,32],
   children={name:dict(pid=x['process'].pid,CPU_limit=[PHASE_CAPS[name]['CPU_soft_seconds'],PHASE_CAPS[name]['CPU_hard_seconds']],blocked_before_science=True) for name,x in children.items()},
   nominal_CPU_hard_sum=NOMINAL_CPU_HARD_SUM,CPU_granularity_reserve=600-NOMINAL_CPU_HARD_SUM,
   allocated_output_bytes=ALLOCATED_OUTPUT_BYTES,total_output_reserve_bytes=TOTAL_CAPS['output_bytes']-ALLOCATED_OUTPUT_BYTES,
   four_log_cap_bytes=LOG_BYTES,per_file_bytes=FILE_BYTES,controller_metadata_bytes=CONTROLLER_BYTES,
   live_shared_cgroup=observe_group(children),memory_current_is_snapshot_not_peak=True))
  for phase in PHASES:
   check();entry=children[phase];proc=entry['process'];before=resource.getrusage(resource.RUSAGE_CHILDREN);started=time.monotonic()
   record=dict(phase=phase,argv=entry['argv'],GPU_fd_poll_count=0,GPU_fd_observations=[],
    GPU_fd_scope='own active PID samples only; no claim about intervals between samples')
   stages.append(record)
   proc.stdin.write((phase+':'+protocol_sha+'\n').encode('ascii'));proc.stdin.flush();proc.stdin.close()
   while proc.poll() is None:
    check();need(time.monotonic()-started<PHASE_CAPS[phase]['wall_seconds']+15,'active phase wall plus cleanup reserve')
    need(total_cpu()+process_cpu(proc.pid)<590,'observed total CPU reserve; hard per-process partitions remain authoritative')
    fds=gpu_fds(proc.pid);record['GPU_fd_poll_count']+=1
    if fds:record['GPU_fd_observations'].append(fds);raise RuntimeError('GPU device FD observed in owned child')
    time.sleep(.2)
   code=proc.wait();after=resource.getrusage(resource.RUSAGE_CHILDREN)
   record.update(exit_code=code,wall_seconds_after_gate=time.monotonic()-started,
    precreated_gate_wait_wall_seconds=started-entry['created'],
    completed_child_CPU_seconds=(after.ru_utime+after.ru_stime)-(before.ru_utime+before.ru_stime),
    RUSAGE_CHILDREN_cumulative_max_RSS_KiB=after.ru_maxrss,
    RSS_scope='cumulative completed-child peak; not independent per-stage RSS')
   need(code==0,'stage failed: '+phase)
   stage_result=json_read(root/phase/'RESULT.json');need(stage_result['completed'],'incomplete stage: '+phase)
   phase_manifest=json_read(root/phase/'OUTPUT_MANIFEST.json')
   for item in phase_manifest:read(root/phase/item['name'],{k:item[k] for k in ('bytes','sha256')})
   record['result']=pin(read(root/phase/'RESULT.json'));record['manifest']=pin(read(root/phase/'OUTPUT_MANIFEST.json'))
   if phase=='applied':
    seal_name='SEALED_ACTIONS.json'
    sealed=json_read(root/phase/seal_name);need(sealed['source_protocol_sha256']==protocol_sha,'next gate requires same protocol seal')
    record['seal']=pin(read(root/phase/seal_name))
   print(json.dumps(record),flush=True)
  input_verify();check();result['completed']=True
 except BaseException as error:
  result['error']=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
 finally:
  stopped=[]
  for entry in children.values():
   proc=entry['process']
   if proc.stdin is not None and not proc.stdin.closed:proc.stdin.close()
   if proc.poll() is None:
    proc.terminate()
    try:proc.wait(timeout=5)
    except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=5)
    stopped.append(proc.pid)
  result['stopped_only_owned_pids']=stopped
 for path in sorted(out.root.glob('*')):
  if path.suffix in ('.stdout','.stderr'):
   raw=read(path);need(len(raw)<=FILE_BYTES,'child log file cap');logs.append(dict(name=path.name,**pin(raw)))
 need(len(logs)<=4 and sum(x['bytes'] for x in logs)<=LOG_BYTES,'four bounded logs')
 out.json('PROCESS_LOGS.json',logs)
 files=[]
 for directory in (*PHASES,'execution'):
  for path in sorted((root/directory).rglob('*')):
   if path.is_file():files.append(dict(name=str(path.relative_to(root)),**pin(read(path))))
 out.json('EVENT_MANIFEST.json',files)
 result.update(total_CPU_seconds=total_cpu(),wall_seconds=time.monotonic()-entered,
  home_free_bytes=os.statvfs(root).f_bavail*os.statvfs(root).f_frsize,home_free_inodes=os.statvfs(root).f_favail,
  controller_max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
  completed_children_cumulative_max_RSS_KiB=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
  output_bytes_before_final_metadata=output_bytes(root),
  completion_requires_terminal_receipt_post_fsync_stdout_and_durable_exit_zero=True)
 result['resource_qualified']=result['total_CPU_seconds']<=600 and result['wall_seconds']<=900 and result['output_bytes_before_final_metadata']<=ALLOCATED_OUTPUT_BYTES
 if not result['resource_qualified']:result['completed']=False
 out.json('EVENT_RESULT.json',result);out.finish()
 before=output_bytes(root)
 final=dict(total_CPU_seconds=total_cpu(),wall_seconds=time.monotonic()-entered,
  output_bytes_before_this_receipt=before,terminal_receipt_bytes=0,output_bytes=before,resource_qualified=False,
  byte_scope='lock plus new applied/evaluation/execution files including this receipt; copied fit/reuse inputs and H durable logs/metadata separate')
 for _ in range(16):
  final['resource_qualified']=final['total_CPU_seconds']<=600 and final['wall_seconds']<=900 and final['output_bytes']<=ALLOCATED_OUTPUT_BYTES
  raw=jb(final);size=len(raw)
  if final['terminal_receipt_bytes']==size and final['output_bytes']==before+size:break
  final['terminal_receipt_bytes']=size;final['output_bytes']=before+size
 else:raise ArithmeticError('terminal receipt size fixed point')
 out.save('TERMINAL_RESOURCE_CHECK.json',raw)
 need(output_bytes(root)==final['output_bytes'],'terminal receipt included in complete output bytes')
 post=dict(completed=result['completed'],resource_qualified=final['resource_qualified'],
  total_CPU_seconds=total_cpu(),wall_seconds=time.monotonic()-entered,output_bytes=output_bytes(root),
  terminal_receipt=pin(raw),scope='after artifact fsync; durable H exit and supervisor teardown still required')
 need(post['total_CPU_seconds']<=600 and post['wall_seconds']<=900,'post-fsync budget')
 print(json.dumps(post),flush=True);signal.alarm(0)
 return 0 if result['completed'] and final['resource_qualified'] else 1

if __name__=='__main__':
 need(len(sys.argv)==3,'ROOT PROTOCOL_SHA required');raise SystemExit(main(sys.argv[1],sys.argv[2]))
