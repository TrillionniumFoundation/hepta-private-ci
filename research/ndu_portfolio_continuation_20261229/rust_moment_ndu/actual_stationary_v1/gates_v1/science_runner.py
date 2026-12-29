import hashlib,json,os,signal,subprocess,sys,time,resource
from pathlib import Path
root=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust');base=root/'continuation-20261229/rust_stationary_ndu_candidate_v1';repo=base/'repo';out=base/'gates_v1'
spec=json.load(sys.stdin);name=spec['name'];assert name.replace('-','').isalnum()
def ident(p):
 b=p.read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
freeze=json.loads((repo/'research/ndu_portfolio_continuation_20261229/rust_moment_ndu/STATIONARY_SOURCE_FREEZE_V1.json').read_text())
expected={**freeze['files'],**freeze['dependencies']}
before={n:ident(repo/n) for n in expected}
assert all(before[n]=={k:v[k] for k in ('bytes','sha256')} for n,v in expected.items())
env=dict(os.environ);env.update(PATH='/home/qian-qi/.cargo/bin:'+env.get('PATH',''),CARGO_TARGET_DIR=str(root/'target'),CARGO_BUILD_JOBS='3',TMPDIR=str(root/'tmp'),PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
so=out/(name+'.stdout.log');se=out/(name+'.stderr.log');assert not so.exists() and not se.exists()
qout=out/'qualification_v1';assert not qout.exists()
def science_limits():
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
start=time.monotonic();timed_out=False
with so.open('wb') as a,se.open('wb') as b:
 p=subprocess.Popen(spec['argv'],cwd=repo/'codex-rs',env=env,stdout=a,stderr=b,start_new_session=True,preexec_fn=science_limits)
 try:code=p.wait(timeout=spec['timeout'])
 except subprocess.TimeoutExpired:
  timed_out=True;os.killpg(p.pid,signal.SIGTERM)
  try:p.wait(timeout=5)
  except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait(timeout=5)
  code=124
after={n:ident(repo/n) for n in expected}
result={'name':name,'argv':spec['argv'],'exit_code':code,'timed_out':timed_out,'elapsed_seconds':time.monotonic()-start,'sources_before':before,'sources_after':after,'source_changed':before!=after,'stdout':ident(so),'stderr':ident(se)}
(out/(name+'.receipt.json')).write_text(json.dumps(result,indent=2)+chr(10))
result['cpu_affinity_count']=1;result['address_space_limit_bytes']=536870912;result['child_peak_rss_kib']=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
(out/(name+'.receipt.json')).write_text(json.dumps(result,indent=2)+chr(10))
print(json.dumps(result))
if code:print(se.read_text(errors='replace')[-16000:],file=sys.stderr)
raise SystemExit(code)
