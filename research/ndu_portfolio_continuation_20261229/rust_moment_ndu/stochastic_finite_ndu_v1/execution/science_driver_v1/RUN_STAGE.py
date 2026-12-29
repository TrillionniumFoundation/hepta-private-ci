import hashlib,json,os,resource,signal,subprocess,sys,time
from pathlib import Path
spec=json.load(sys.stdin)
root=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust')
base=Path(spec['base']);repo=base/'repo';out=base/spec.get('gate_directory','gates_v1')
assert base.resolve().is_relative_to((root/'continuation-20261229').resolve())
def ident(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for block in iter(lambda:f.read(1048576),b''):h.update(block)
 return {'bytes':path.stat().st_size,'sha256':h.hexdigest()}
fpath=repo/spec['freeze']
assert ident(fpath)['sha256']==spec['freeze_sha256']
freeze=json.loads(fpath.read_text());expected={}
for group in ('stage_files','inherited_scientific_sources','build_dependencies'):
 for name,value in freeze[group].items():
  assert not Path(name).is_absolute() and '..' not in Path(name).parts
  item={k:value[k] for k in ('bytes','sha256')}
  assert name not in expected or expected[name]==item
  expected[name]=item
before={name:ident(repo/name) for name in expected}
assert len(expected)==148
assert before==expected
prior_expected={name:{k:item[k] for k in ('bytes','sha256')} for name,item in freeze.get(spec.get('prior_artifact_key','prior_stationary_artifacts'),{}).items()}
prior_before={name:ident(Path(item['path'])) for name,item in freeze.get(spec.get('prior_artifact_key','prior_stationary_artifacts'),{}).items()}
assert prior_before==prior_expected
name=spec['name'];assert name.replace('-','').isalnum()
env=dict(os.environ);env.update(PATH='/home/qian-qi/.cargo/bin:'+env.get('PATH',''),CARGO_TARGET_DIR=str(Path(spec.get('cargo_target',str(root/'target')))),CARGO_BUILD_JOBS='3',TMPDIR=str(root/'tmp'),PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
so=out/(name+'.stdout.log');se=out/(name+'.stderr.log')
assert not so.exists() and not se.exists()
def child_limits():
 science=bool(spec.get('science'))
 available=sorted(os.sched_getaffinity(0))
 os.sched_setaffinity(0,set(available[:1 if science else min(3,len(available))]))
 bound=536870912 if science else 17179869184
 resource.setrlimit(resource.RLIMIT_AS,(bound,bound))
 limits={'cpu_affinity':sorted(os.sched_getaffinity(0)),'address_space_limit_bytes':list(resource.getrlimit(resource.RLIMIT_AS)),'blas_threads':1,'cargo_build_jobs':3,'scientific_stage':science}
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
start=time.monotonic();timed_out=False;cleanup={}
with so.open('xb') as a,se.open('xb') as b:
 process=subprocess.Popen(spec['argv'],cwd=repo/'codex-rs',env=env,stdout=a,stderr=b,start_new_session=True,preexec_fn=child_limits)
 try:
  try:code=process.wait(timeout=spec['timeout'])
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
  cleanup['performed_before_artifact_reads']=True
after={name:ident(repo/name) for name in expected}
prior_after={name:ident(Path(item['path'])) for name,item in freeze.get(spec.get('prior_artifact_key','prior_stationary_artifacts'),{}).items()}
result={'name':spec['name'],'argv':spec['argv'],'exit_code':code,'timed_out':timed_out,'elapsed_seconds':time.monotonic()-start,'child_peak_rss_kib':resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,'sources_before':before,'sources_after':after,'source_changed':before!=after,'prior_inputs_before':prior_before,'prior_inputs_after':prior_after,'prior_input_changed':prior_before!=prior_after,'stdout':ident(so),'stderr':ident(se),'scientific_stage':bool(spec.get('science')),'owned_group_cleanup':cleanup}
(out/(spec['name']+'.receipt.json')).write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({key:result[key] for key in ('name','exit_code','timed_out','elapsed_seconds','child_peak_rss_kib','source_changed','stdout','stderr')}))
if code:print(se.read_text(errors='replace')[-16000:],file=sys.stderr)
raise SystemExit(code if code else (90 if before!=after or prior_before!=prior_after else 0))
