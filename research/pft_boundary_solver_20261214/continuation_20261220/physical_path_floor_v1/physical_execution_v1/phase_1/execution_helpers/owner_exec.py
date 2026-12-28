from pathlib import Path
import hashlib,json,os,sys,time
root=Path(sys.argv[1]);phase=int(sys.argv[2]);expected=json.loads(sys.argv[3])
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
for name,sha in expected['files'].items():
    if digest(root/name)!=sha:raise RuntimeError('immediate pre-exec file binding differs: '+name)
if (root/f'phase_{phase}_started.json').exists() or (root/f'phase_{phase}_result.json').exists():
    raise RuntimeError('owner phase already started or ended; no replay')
rel=next(x.split(':',2)[2] for x in Path('/proc/self/cgroup').read_text().splitlines() if x.startswith('0::'))
cg=Path('/sys/fs/cgroup')/rel.lstrip('/')
resource={'cpu_max':(cg/'cpu.max').read_text().strip(),'memory_max':(cg/'memory.max').read_text().strip(),'nice':os.getpriority(os.PRIO_PROCESS,0)}
if resource!={'cpu_max':'100000 100000','memory_max':'268435456','nice':15}:
    raise RuntimeError('owner external admission differs')
argv=['/usr/bin/python3','-I','-S','-B',str(root/'owner_worker.py'),'--input',str(root/'INPUT.json'),
      '--request',str(root/f'phase_{phase}_request.json'),'--state',str(root),'--phase',str(phase)]
record={'schema':'pft.physical-path-floor.owner-exec-start.v1','host_alias':expected['host'],
        'owner_id':expected['owner_id'],'phase':phase,'argv':argv,'expected_files':expected['files'],
        'source_commit':expected['source_commit'],'run_manifest_sha256':expected['run_manifest_sha256'],
        'resource_observation':resource,'outer_timeout_seconds':60,'exec_unix_seconds':time.time(),
        'pid_before_exec':os.getpid(),'automatic_retries':0}
with (root/f'phase_{phase}_EXEC_STARTED.json').open('x') as f:
    json.dump(record,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
out=os.open(root/f'phase_{phase}.stdout.log',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
err=os.open(root/f'phase_{phase}.stderr.log',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
os.dup2(out,1);os.dup2(err,2);os.close(out);os.close(err)
os.execv(argv[0],argv)
