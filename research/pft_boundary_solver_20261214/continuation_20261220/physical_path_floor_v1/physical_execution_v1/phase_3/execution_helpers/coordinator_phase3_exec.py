from pathlib import Path
import hashlib,json,os,sys,time
expected_python="/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-runtime-recovery-v1/venv/bin/python"
if sys.executable!=expected_python or sys.prefix!=str(Path(expected_python).parent.parent):
    raise RuntimeError('registered absolute coordinator virtualenv differs')
root=Path(sys.argv[1]);source=Path(sys.argv[2]);stage=sys.argv[3];model=sys.argv[4]
phase=int(stage[-1]);timeout=1200 if phase==2 else 60
freeze_sha=hashlib.sha256((source/'SOURCE_FREEZE.json').read_bytes()).hexdigest()
registration=root/'prepared_v1'/'DISPATCH_REGISTRATION.json'
if freeze_sha!='2b8a4f34406dc8dd622189da1a4d12ab8ba9e66031739a8c63b7c90729b413bc':
    raise RuntimeError('authoritative source freeze differs')
if hashlib.sha256(registration.read_bytes()).hexdigest()!='1f0f82eab9fc14b4b9a8ec1274ff26a8a404e353ef5d03731b3e3df5924fd531':
    raise RuntimeError('published input dispatch registration differs')
rel=next(x.split(':',2)[2] for x in Path('/proc/self/cgroup').read_text().splitlines() if x.startswith('0::'))
cg=Path('/sys/fs/cgroup')/rel.lstrip('/')
resource={'cpu_max':(cg/'cpu.max').read_text().strip(),'memory_max':(cg/'memory.max').read_text().strip(),'nice':os.getpriority(os.PRIO_PROCESS,0)}
if resource!={'cpu_max':'100000 100000','memory_max':'1073741824','nice':15}:
    raise RuntimeError('coordinator actual resource admission differs')
environment={key:os.environ.get(key) for key in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','MALLOC_ARENA_MAX']}
if any(v!='2' for v in environment.values()):raise RuntimeError('coordinator frozen environment differs')
argv=[expected_python,'-u','-B',str(source/'run_local_stage.py'),stage,'--model',model,
      '--output',str(root/'prepared_v1'),'--source-commit','4e434a54af16801763835e65979decbad6fe69e0']
record={'schema':'pft.physical-path-floor.coordinator-exec-start.v1','phase':phase,'argv':argv,
        'source_freeze_sha256':freeze_sha,'published_input_manifest_commit':'aad17b032561d5a5eeac15e7b164dbdf8ab6621c',
        'resource_observation':resource,'environment':environment,'outer_timeout_seconds':timeout,
        'exec_unix_seconds':time.time(),'pid_before_exec':os.getpid(),'automatic_retries':0}
with (root/f'PHASE{phase}_COORDINATOR_EXEC_STARTED.json').open('x') as f:
    json.dump(record,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
out=os.open(root/f'PHASE{phase}_COORDINATOR.stdout.log',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
err=os.open(root/f'PHASE{phase}_COORDINATOR.stderr.log',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
os.dup2(out,1);os.dup2(err,2);os.close(out);os.close(err)
os.execv(argv[0],argv)
