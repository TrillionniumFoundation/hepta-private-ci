import hashlib,json,os,sys,time
from pathlib import Path
root=Path(sys.argv[1]);argv=json.loads(sys.argv[2])
preflight=root/'PREFLIGHT_RESULT.json'
preflight_sha=hashlib.sha256(preflight.read_bytes()).hexdigest()
if preflight_sha!='9e0aa9b5c8a7c25c5111295891b0a43c451a74933959cebbb6e56755ac15cefd':
    raise RuntimeError('accepted preflight bytes differ')
if json.loads(preflight.read_text())['complete'] is not True:
    raise RuntimeError('preflight was not accepted')
cg_rel=next(line.split(':',2)[2] for line in Path('/proc/self/cgroup').read_text().splitlines() if line.startswith('0::'))
cg=Path('/sys/fs/cgroup')/cg_rel.lstrip('/')
resource={'cpu_max':(cg/'cpu.max').read_text().strip(),'memory_max':(cg/'memory.max').read_text().strip(),'nice':os.getpriority(os.PRIO_PROCESS,0)}
if resource!={'cpu_max':'100000 100000','memory_max':'1073741824','nice':15}:
    raise RuntimeError('actual preparation resource admission differs')
names=['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','MALLOC_ARENA_MAX']
environment={name:os.environ.get(name) for name in names}
if any(v!='2' for v in environment.values()):raise RuntimeError('registered preparation environment differs')
record={'schema':'pft.physical-path-floor.prepare-exec-start.v1','argv':argv,
        'source_commit':'4e434a54af16801763835e65979decbad6fe69e0',
        'source_freeze_sha256':'2b8a4f34406dc8dd622189da1a4d12ab8ba9e66031739a8c63b7c90729b413bc',
        'preflight_sha256':preflight_sha,'exec_unix_seconds':time.time(),'pid_before_exec':os.getpid(),
        'resources_observed':resource,'environment':environment,'outer_timeout_seconds':60,
        'automatic_retries':0,'owner_dispatches':0,'stdout_path':'PREPARE.stdout.log','stderr_path':'PREPARE.stderr.log'}
with (root/'PREPARE_EXEC_STARTED.json').open('x') as f:
    json.dump(record,f,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
out=os.open(root/'PREPARE.stdout.log',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
err=os.open(root/'PREPARE.stderr.log',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
os.dup2(out,1);os.dup2(err,2);os.close(out);os.close(err)
os.execv(argv[0],argv)
