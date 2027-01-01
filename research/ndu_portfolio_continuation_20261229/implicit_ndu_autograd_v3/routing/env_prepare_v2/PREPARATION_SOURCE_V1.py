import hashlib,json,os,signal,subprocess,time
from pathlib import Path
C=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229');B=C/'execution/implicit_autograd_environment_bundle_v1'
D=C/'execution/implicit_autograd_environment_rog_prepare_v1';D.mkdir(mode=0o700,exist_ok=False);os.umask(0o077)
def ident(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def put(name,b):
 with (D/name).open('xb') as f:f.write(b)
def js(name,o):put(name,(json.dumps(o,sort_keys=True,indent=2)+'\n').encode())
args=['/home/qian-qi/.local/bin/hepta-compute','evaluate','--provider','kaggle','--accelerator','cpu','--timeout','600','--json']
js('kaggle.invocation.json',dict(argv=args));t=time.monotonic()
with (D/'kaggle.stdout').open('xb') as out,(D/'kaggle.stderr').open('xb') as err:
 child=subprocess.Popen(args,stdout=out,stderr=err,start_new_session=True)
 try:code=child.wait(timeout=80);timed_out=False
 except subprocess.TimeoutExpired:
  os.killpg(child.pid,signal.SIGTERM)
  try:code=child.wait(timeout=5)
  except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);code=child.wait(timeout=2)
  timed_out=True
raw=(D/'kaggle.stdout').read_bytes();err=(D/'kaggle.stderr').read_bytes()
obj=json.loads(raw) if raw else {};evaluation=obj.get('evaluation',obj)
if not isinstance(evaluation,dict):raise RuntimeError('unrecognized observation')
rows=evaluation.get('candidates',[])
safe=[{k:r[k] for k in ['provider','account','ready','authenticated','blockers','active_runtime_count'] if k in r} for r in rows]
js('KAGGLE_OBSERVATION.json',dict(argv=args,returncode=code,timed_out=timed_out,elapsed_seconds=time.monotonic()-t,raw_stdout=ident(raw),raw_stderr=ident(err),candidates=safe,raw_top_level_keys=list(obj)))
assert rows,'candidate payload missing; inspect original before route decision'
assert not any(r.get('ready') is True for r in rows),'A ready Kaggle route requires normal plan before ROG observation'
for p,identity in [(B/'source.py',dict(bytes=15558,sha256='b8b1f13375afa534bd74bd2512a110ac536442f973b380f688ca3936089512e7')),(B/'SOURCE_FREEZE_V1.json',dict(bytes=2225,sha256='fa7e19dfab00ec5f04788b593010807ce4b761685cf973a2aa3e4bc494a8be50'))]:assert ident(p.read_bytes())==identity
A=C/'execution/implicit_autograd_environment_actual_rog_v1';assert not A.exists();A.mkdir(mode=0o700)
inv=dict(host='rog',executable='/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python',args=['-B',str(B/'source.py')],cwd=str(A),env=dict(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1'),idempotency_key='ndu-implicit-env-observe-rog-ca8ebade3ce1-v1',cpu_quota_percent=100,memory_max_bytes=2147483648,timeout_seconds=120,nice=10)
js('ROG_INVOCATION.json',inv)
js('ROUTE_REVIEW.json',dict(schema='hepta.implicit-autograd-environment-route.v1',colab_request_v1='ndu-implicit-env-ca8ebade3ce1-v1',colab_error_v1='NO_READY_ACCOUNT / ACCOUNT_OR_REQUEST_BUSY',colab_request_v2='ndu-implicit-env-ca8ebade3ce1-v2',colab_error_v2='NO_READY_ACCOUNT / EXISTING_RUNTIME_REQUIRES_EXPLICIT_BINDING',kaggle_observation=ident((D/'KAGGLE_OBSERVATION.json').read_bytes()),own_external_runtime_adoption=False,provider_allocated=False,scientific_qualification_executed=False,source_unchanged=True,scope='Prior version/resource observation only; AS16GiB child and requested separate H2GiB outer cap reported separately.'))
print(json.dumps(dict(prepared=True,kaggle_returncode=code,kaggle_candidates=safe,actual_root=str(A),invocation=inv,source=ident((B/'source.py').read_bytes()),route_review=ident((D/'ROUTE_REVIEW.json').read_bytes())),sort_keys=True))
