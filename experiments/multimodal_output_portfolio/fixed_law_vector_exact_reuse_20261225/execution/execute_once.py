from pathlib import Path
import datetime,hashlib,json,os,signal,subprocess,sys,time,traceback,zipfile
HERE=Path(__file__).resolve().parent
if len(sys.argv)!=3:raise RuntimeError('Actual publication commit and executor manifest SHA required')
import re,platform
if not re.fullmatch('[0-9a-f]{40}',sys.argv[1]):raise RuntimeError('Invalid complete publication pin')
raw=(HERE/'EXECUTOR_MANIFEST.json').read_bytes()
if hashlib.sha256(raw).hexdigest()!=sys.argv[2]:raise RuntimeError('Executor manifest differs')
for name,binding in json.loads(raw)['files'].items():
    data=(HERE/name).read_bytes()
    if {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}!=binding:raise RuntimeError('Executor source differs')
fixed=json.loads((HERE/'PLAN_FIXED.json').read_bytes())
plan={k:fixed[k] for k in ('source','reference_source','source_manifest_sha256','runtime_profile','output')}
plan['source_commit']=sys.argv[1]
preflight=fixed['preflight']
if sys.executable!=preflight['sys_executable'] or platform.python_implementation()!='CPython' or platform.python_version()!='3.12.16':raise RuntimeError('Preflight interpreter changed')
if hashlib.sha256(Path(sys.executable).resolve().read_bytes()).hexdigest()!=preflight['executable_sha256']:raise RuntimeError('Actual interpreter binary changed')
ORIGIN=HERE
HERE=Path(fixed['control'])
if any(p.exists() for p in (HERE,Path(plan['output']),Path(fixed['transport_archive']))):raise RuntimeError('A unique attempt destination already exists')
HERE.mkdir(parents=True,exist_ok=False)
for name in ('execute_once.py','PLAN_FIXED.json','EXECUTOR_MANIFEST.json'):(HERE/name).write_bytes((ORIGIN/name).read_bytes())
(HERE/'PLAN.json').write_text(json.dumps(plan,sort_keys=True,indent=2)+'\n')
(HERE/'PREFLIGHT.json').write_text(json.dumps(preflight,sort_keys=True,indent=2)+'\n')
argv=[sys.executable,str(Path(plan['source'])/'run_reuse_once.py'),str(HERE/'PLAN.json')]
env=os.environ.copy();env.update({n:'1' for n in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','PYTHONDONTWRITEBYTECODE')})
def put(path,value):path.write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n')
def identity(path):b=path.read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
receipt={'schema':'hepta.exact-reuse.external-first.v1','source_commit':plan['source_commit'],'source_manifest_sha256':plan['source_manifest_sha256'],'argv':argv,'environment_overrides':{n:env[n] for n in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','PYTHONDONTWRITEBYTECODE')},'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'outer_timeout_seconds':120,'scientific_child_seconds':90,'starts':0,'status':'starting','automatic_retries':0}
put(HERE/'EXECUTION.json',receipt)
start=time.perf_counter()
try:
    with (HERE/'outer.stdout').open('wb') as out,(HERE/'outer.stderr').open('wb') as err:
        process=subprocess.Popen(argv,stdout=out,stderr=err,env=env,start_new_session=True)
        receipt['starts']=1
        try:
            code=process.wait(timeout=max(0.,start+120-time.perf_counter()))
            receipt.update(status='passed' if code==0 else 'failed',exit_code=code,timeout=False)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid,signal.SIGKILL);process.wait()
            receipt.update(status='failed',exit_code=process.returncode,timeout=True,signal='SIGKILL to complete dedicated process group')
except BaseException as error:
    if 'process' in locals() and process.poll() is None:
        os.killpg(process.pid,signal.SIGKILL);process.wait()
    receipt.update(status='failed',error=repr(error),traceback=traceback.format_exc())
finally:
    receipt['outer_wall_seconds']=time.perf_counter()-start
    receipt['finished_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
    put(HERE/'EXECUTION.json',receipt)
    root=Path(plan['output']);members={}
    for label,directory in [('control',HERE),('retained',root)]:
        if directory.exists():
            for path in sorted(directory.rglob('*')):
                if path.is_file():members[label+'/'+str(path.relative_to(directory))]=identity(path)
    put(HERE/'TRANSPORT_MANIFEST.json',{'files':members,'retains_complete_first_prefix':True,'external_archive_collection_is_separate_from_120_second_execution_limit':True})
    archive=Path(fixed['transport_archive'])
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name in members:
            label,relative=name.split('/',1);z.write((HERE if label=='control' else root)/relative,name)
        z.write(HERE/'TRANSPORT_MANIFEST.json','control/TRANSPORT_MANIFEST.json')
    put(HERE/'TRANSPORT_RECEIPT.json',{'archive':str(archive),**identity(archive),'members':len(members)+1,'execution':receipt,'collection_wall_seconds':time.perf_counter()-start-receipt['outer_wall_seconds']})
print(json.dumps(receipt,sort_keys=True))
sys.exit(0 if receipt['status']=='passed' else 1)
