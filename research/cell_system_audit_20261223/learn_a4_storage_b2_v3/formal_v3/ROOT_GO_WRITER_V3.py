import hashlib,json,os,pathlib,stat,sys
x=json.loads(sys.stdin.read())
import time
pre=x['launch_preconditions']
if any(os.path.lexists(p) for p in pre['new_absent_paths']): raise ValueError('fresh study and transport roots required')
now=int(time.time()*1000)
if not pre['valid_from_ms']<=now or now+pre['outer_limit_seconds']*1000>=pre['expires_ms']: raise ValueError('original fixed lease insufficient')
sv=os.statvfs(pre['disk_path']); available=sv.f_bavail*sv.f_frsize
if available<pre['minimum_available_bytes']: raise ValueError('original storage planning reserve unavailable')

import re
rc=x['runtime_contract']
groups=[line[3:] for line in pathlib.Path('/proc/self/cgroup').read_text().splitlines() if line.startswith('0::')]
if len(groups)!=1: raise ValueError('one actual unified runtime cgroup required')
match=re.fullmatch(r'hepta-runtime-job-([0-9a-f]+-[0-9a-f]+-[0-9a-f]+)[.]service',pathlib.PurePosixPath(groups[0]).name)
if match is None: raise ValueError('actual original h systemd supervisor required')
job_id=match.group(1); job=pathlib.Path(rc['jobs_root'])/job_id
if any(z.is_symlink() for z in (job,*job.parents)): raise ValueError('actual regular runtime root required')
runner=job/'runner.py'; stat0=runner.stat(); rr=runner.read_bytes(); stat1=runner.stat()
if stat0.st_size>65536 or stat0.st_size!=len(rr) or stat0.st_mtime_ns!=stat1.st_mtime_ns or stat0.st_ctime_ns!=stat1.st_ctime_ns or hashlib.sha256(rr).hexdigest()!=rc['runner_sha256']: raise ValueError('original reviewed runtime runner required')
if os.readlink('/proc/self/exe')!=rc['controller_executable']['path'] or os.readlink('/proc/'+str(os.getppid())+'/exe')!=rc['controller_executable']['path']: raise ValueError('original controller and supervisor executable')
request=json.loads((job/'request.json').read_text()); started=json.loads((job/'started.json').read_text()); child=json.loads((job/'child.json').read_text())
if request['job_id']!=job_id or started['job_id']!=job_id or child['pid']!=os.getpid() or started['supervisor_pid']!=os.getppid() or request['launch_nonce']!=started['launch_nonce'] or (job/'exit.json').exists(): raise ValueError('original live job identity')
runtime_observation={'job_id':job_id,'runner_sha256':hashlib.sha256(rr).hexdigest(),'controller_pid':os.getpid(),'supervisor_pid':os.getppid(),'request_digest':request['request_digest'],'launch_nonce':started['launch_nonce'],'boot_id':pathlib.Path('/proc/sys/kernel/random/boot_id').read_text().strip(),'cgroup':groups[0]}

for p in x['pins']:
 q=pathlib.Path(p['path'])
 if not q.is_absolute() or any(z.is_symlink() for z in (q,*q.parents)): raise ValueError('regular absolute original required')
 with q.open('rb') as f:
  a=os.fstat(f.fileno())
  if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or a.st_size!=p['bytes'] or a.st_size>268435456: raise ValueError('pin size/type')
  raw=f.read();b=os.fstat(f.fileno())
 if any(getattr(a,k)!=getattr(b,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')) or hashlib.sha256(raw).hexdigest()!=p['sha256']: raise ValueError('original pin changed')
q=pathlib.Path(x['output'])
if not q.is_absolute() or any(z.is_symlink() for z in (q,*q.parents)): raise ValueError('output path')
raw=(json.dumps(x['go'],sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
with q.open('xb') as f:
 f.write(raw);f.flush();os.fsync(f.fileno())
fd=os.open(q.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
try: os.fsync(fd)
finally: os.close(fd)
print(json.dumps({'path':str(q),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'pins_checked':len(x['pins']),'metadata_only':True,'prelaunch_available_bytes':available,'minimum_available_bytes':pre['minimum_available_bytes'],'fresh_output_and_transport_absent':True,'fresh_runtime':runtime_observation,'prelaunch_unix_ms':now}),flush=True)
