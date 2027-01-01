import ctypes,hashlib,json,os,resource,signal,subprocess,sys,time
from pathlib import Path
spec=json.load(sys.stdin)
assert spec['science'] is True and spec['timeout']==240
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
root=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust')
base=Path(spec['base']);repo=base/'repo';out=base/spec.get('gate_directory','gates_v1')
assert base.resolve().is_relative_to((root/'continuation-20261229').resolve())
def ident(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for block in iter(lambda:f.read(1048576),b''):h.update(block)
 return {'bytes':path.stat().st_size,'sha256':h.hexdigest()}
fpath=Path(spec['freeze']);assert fpath.resolve().is_relative_to(base.resolve())
assert ident(fpath)['sha256']==spec['freeze_sha256']
freeze=json.loads(fpath.read_text());expected={}
for value in freeze['all_inputs']:
 name=value['path'];path=Path(name)
 assert path.is_absolute() and path.resolve().is_relative_to(base.resolve())
 item={k:value[k] for k in ('bytes','sha256')}
 assert name not in expected
 expected[name]=item
before={name:ident(Path(name)) for name in expected}
assert len(expected)==210
assert before==expected
prior_expected={name:{k:item[k] for k in ('bytes','sha256')} for name,item in spec['pinned_inputs'].items()}
prior_before={name:ident(Path(name)) for name in prior_expected}
assert prior_before==prior_expected
name=spec['name'];assert name.replace('-','').isalnum()
env=dict(os.environ);env.update(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
so=out/(name+'.stdout.log');se=out/(name+'.stderr.log')
assert not so.exists() and not se.exists()
def child_limits():
 science=True
 assert spec['science'] is True and spec['timeout']==240
 available=sorted(os.sched_getaffinity(0))
 os.sched_setaffinity(0,set(available[:1]))
 bound=536870912
 resource.setrlimit(resource.RLIMIT_AS,(bound,bound))
 limits={'cpu_affinity':sorted(os.sched_getaffinity(0)),'address_space_limit_bytes':list(resource.getrlimit(resource.RLIMIT_AS)),'blas_threads':1,'scientific_stage':science}
 relative=next(row.split(':',2)[2] for row in Path('/proc/self/cgroup').read_text().splitlines() if row.startswith('0::'))
 group=Path('/sys/fs/cgroup')/relative.lstrip('/')
 memory=(group/'memory.max').read_text().strip();cpu=(group/'cpu.max').read_text().strip()
 members=[int(token) for token in (group/'cgroup.procs').read_text().split()]
 quota,period=cpu.split()
 assert memory=='536870912' and os.getpid() in members and quota!='max' and int(quota)<=int(period)
 limits.update(cgroup_path=str(group),memory_max=memory,cpu_max=cpu,own_pid=os.getpid(),own_pid_in_group=True)
 data=(json.dumps(limits,indent=2)+'\n').encode()
 names=[spec['name']+'.resources.json']
 if science:names.append('SCIENTIFIC_RESOURCE_LIMITS.json')
 for filename in names:
  fd=os.open(str(out/filename),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
  try:os.write(fd,data)
  finally:os.close(fd)
def live_owned_group(pgid):
 relative=next(row.split(':',2)[2] for row in Path('/proc/self/cgroup').read_text().splitlines() if row.startswith('0::'))
 live=[]
 for token in (Path('/sys/fs/cgroup')/relative.lstrip('/')/'cgroup.procs').read_text().split():
  try:raw=(Path('/proc')/token/'stat').read_text()
  except (FileNotFoundError,ProcessLookupError):continue
  fields=raw[raw.rfind(')')+2:].split()
  if int(fields[2])==pgid:
   assert int(fields[3])==pgid
   if fields[0]!='Z':live.append(int(token))
 return sorted(live)
libc=ctypes.CDLL(None,use_errno=True)
assert libc.prctl(36,1,0,0,0)==0
subreaper=ctypes.c_int()
assert libc.prctl(37,ctypes.byref(subreaper),0,0,0)==0 and subreaper.value==1
start=time.monotonic();timed_out=False;cleanup={'subreaper':subreaper.value}
with so.open('xb') as a,se.open('xb') as b:
 process=subprocess.Popen(spec['argv'],cwd=Path(spec['qualification_directory']),env=env,stdout=a,stderr=b,start_new_session=True,preexec_fn=child_limits)
 try:
  try:code=process.wait(timeout=max(.001,start+spec['timeout']-time.monotonic()))
  except subprocess.TimeoutExpired:timed_out=True;code=124
 finally:
  try:os.killpg(process.pid,signal.SIGKILL);cleanup['signal_sent']=True
  except ProcessLookupError:cleanup['signal_sent']=False
  cleanup['leader_exit_code']=process.wait(timeout=5)
  cleanup['pgid']=process.pid
  cleanup_deadline=time.monotonic()+5
  live=live_owned_group(process.pid)
  while live and time.monotonic()<cleanup_deadline:
   time.sleep(.02);live=live_owned_group(process.pid)
  assert not live,'owned process group has live descendants after SIGKILL'
  cleanup['live_descendants_after']=live
  reaped=[];reap_deadline=time.monotonic()+5;echild=False
  while time.monotonic()<reap_deadline:
   try:pid,status=os.waitpid(-1,os.WNOHANG)
   except ChildProcessError:echild=True;break
   if pid:reaped.append({'pid':pid,'wait_status':status})
   else:time.sleep(.01)
  cleanup.update(reaped=reaped,echild=echild)
  assert echild,'owned descendants not fully reaped; artifact I/O refused'
  assert not live_owned_group(process.pid)
  cleanup['performed_before_artifact_reads']=True
scientific_supervision_seconds=time.monotonic()-start
after={name:ident(Path(name)) for name in expected}
prior_after={name:ident(Path(name)) for name in prior_expected}
result={'name':spec['name'],'argv':spec['argv'],'exit_code':code,'timed_out':timed_out,'elapsed_seconds':time.monotonic()-start,'scientific_supervision_seconds':scientific_supervision_seconds,'child_peak_rss_kib':resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,'sources_before':before,'sources_after':after,'source_changed':before!=after,'prior_inputs_before':prior_before,'prior_inputs_after':prior_after,'prior_input_changed':prior_before!=prior_after,'stdout':ident(so),'stderr':ident(se),'scientific_stage':bool(spec.get('science')),'owned_group_cleanup':cleanup}
(out/(spec['name']+'.receipt.json')).write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({key:result[key] for key in ('name','exit_code','timed_out','elapsed_seconds','child_peak_rss_kib','source_changed','stdout','stderr')}))
if code:print(se.read_text(errors='replace')[-16000:],file=sys.stderr)
raise SystemExit(code if code else (90 if before!=after or prior_before!=prior_after else 0))