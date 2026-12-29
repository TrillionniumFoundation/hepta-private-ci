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
assert before==expected
prior_expected={name:{k:item[k] for k in ('bytes','sha256')} for name,item in freeze.get(spec.get('prior_artifact_key','prior_stationary_artifacts'),{}).items()}
prior_before={name:ident(Path(item['path'])) for name,item in freeze.get(spec.get('prior_artifact_key','prior_stationary_artifacts'),{}).items()}
assert prior_before==prior_expected
name=spec['name'];assert name.replace('-','').isalnum()
env=dict(os.environ);env.update(PATH='/home/qian-qi/.cargo/bin:'+env.get('PATH',''),CARGO_TARGET_DIR=str(Path(spec.get('cargo_target',str(root/'target')))),CARGO_BUILD_JOBS='3',TMPDIR=str(root/'tmp'),PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
so=out/(name+'.stdout.log');se=out/(name+'.stderr.log')
assert not so.exists() and not se.exists()
def science_limits():
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
 limits={'cpu_affinity':sorted(os.sched_getaffinity(0)),'address_space_limit_bytes':list(resource.getrlimit(resource.RLIMIT_AS)),'blas_threads':1}
 data=(json.dumps(limits,indent=2)+'\n').encode()
 fd=os.open(str(out/'SCIENTIFIC_RESOURCE_LIMITS.json'),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 try:os.write(fd,data)
 finally:os.close(fd)
start=time.monotonic();timed_out=False
with so.open('xb') as a,se.open('xb') as b:
 process=subprocess.Popen(spec['argv'],cwd=repo/'codex-rs',env=env,stdout=a,stderr=b,start_new_session=True,preexec_fn=science_limits if spec.get('science') else None)
 try:code=process.wait(timeout=spec['timeout'])
 except subprocess.TimeoutExpired:
  timed_out=True;os.killpg(process.pid,signal.SIGTERM)
  try:process.wait(timeout=5)
  except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=5)
  code=124
after={name:ident(repo/name) for name in expected}
prior_after={name:ident(Path(item['path'])) for name,item in freeze.get(spec.get('prior_artifact_key','prior_stationary_artifacts'),{}).items()}
result={'name':spec['name'],'argv':spec['argv'],'exit_code':code,'timed_out':timed_out,'elapsed_seconds':time.monotonic()-start,'child_peak_rss_kib':resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,'sources_before':before,'sources_after':after,'source_changed':before!=after,'prior_inputs_before':prior_before,'prior_inputs_after':prior_after,'prior_input_changed':prior_before!=prior_after,'stdout':ident(so),'stderr':ident(se),'scientific_stage':bool(spec.get('science'))}
(out/(spec['name']+'.receipt.json')).write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({key:result[key] for key in ('name','exit_code','timed_out','elapsed_seconds','child_peak_rss_kib','source_changed','stdout','stderr')}))
if code:print(se.read_text(errors='replace')[-16000:],file=sys.stderr)
raise SystemExit(code if code else (90 if before!=after or prior_before!=prior_after else 0))
