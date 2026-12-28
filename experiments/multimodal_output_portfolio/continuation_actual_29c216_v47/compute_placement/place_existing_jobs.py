"""Move four explicitly owned existing job process trees to distinct single CPUs."""
from pathlib import Path
import hashlib,json,os,resource,signal,stat,time
OUT=Path('/home/qian-qi/HeptaRuntimeTasks/ndu-compute-placement-29c21622-v1')
JOBS=(('1a2bdf20f82-49c7-b8c0',1456187,2),('1a2be25325c-49c7-bfe1',1794868,4),('1a2be2548e5-49c7-bfe5',1795102,6),('1a2be255b14-49c7-bfe9',1795389,8))
def wire(v):return (json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def save(n,v):
 b=wire(v);p=OUT/n
 with p.open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
 assert p.read_bytes()==b
 fd=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
 try:os.fsync(fd)
 finally:os.close(fd)
 return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def current(pid,job):
 p=Path('/proc')/str(pid);s=p.stat()
 if s.st_uid!=os.getuid():raise ValueError('Exact existing process owner')
 raw=(p/'stat').read_text();start=int(raw[raw.rindex(')')+2:].split()[19])
 group=(p/'cgroup').read_text()
 unit='hepta-runtime-job-'+job+'.service'
 if not any(unit in line.split('/')for line in group.splitlines()):raise ValueError('Exact original systemd unit ownership')
 return {'pid':pid,'start_ticks':start,'uid':s.st_uid,'affinity':sorted(os.sched_getaffinity(pid)),
         'children':[int(x)for x in (p/'task'/str(pid)/'children').read_text().split()],'cgroup':group}
resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20));resource.setrlimit(resource.RLIMIT_CPU,(15,20))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
signal.signal(signal.SIGALRM,lambda *_:os._exit(124));signal.alarm(25)
os.umask(0o077);assert OUT.resolve()==OUT and not OUT.exists();OUT.mkdir(mode=0o700)
available=os.sched_getaffinity(0);plans=[];changes=[];errors=[]
try:
 for job,supervisor,cpu in JOBS:
  if cpu not in available:raise ValueError('Chosen CPU must be already available to this account')
  try:
   parent=current(supervisor,job)
  except (FileNotFoundError,ProcessLookupError):
   plans.append({'job':job,'supervisor':supervisor,'cpu':cpu,'finished_before_observation':True,'targets':[]});continue
  queue=list(parent['children']);seen=set();targets=[]
  while queue:
   pid=queue.pop(0)
   if pid in seen:continue
   seen.add(pid)
   if len(seen)>16:raise ValueError('Bounded explicit original process tree')
   old=current(pid,job)
   if old['affinity']!=[0]:raise ValueError('Expected original single-core placement; refuse another operator change')
   targets.append(old);queue.extend(old['children'])
  plans.append({'job':job,'supervisor':parent,'cpu':cpu,'targets':targets})
 save('BEFORE.json',{'plans':plans,'available':sorted(available),'sampled_unix_ns':time.time_ns()})
 for plan in plans:
  for original in plan['targets']:
   pid=original['pid'];job=plan['job'];now=current(pid,job)
   if now['start_ticks']!=original['start_ticks']or now['affinity']!=original['affinity']:
    raise ValueError('Current process identity/placement changed before mutation')
   os.sched_setaffinity(pid,{plan['cpu']})
   after=current(pid,job)
   item={'job':job,'before':original,'after':after,'requested_cpu':plan['cpu']}
   changes.append(item);save('CHANGE_%02d.json'%len(changes),item)
   if after['start_ticks']!=original['start_ticks']or after['affinity']!=[plan['cpu']]:
    raise ValueError('Exact actual post-placement readback')
except BaseException as exc:
 errors.append({'type':type(exc).__name__,'message':str(exc)})
result={'schema':'ndu.existing-job-single-cpu-placement.v1','passed':not errors,'plans':plans,'changes':changes,
        'errors':errors,'scientific_processes_started_or_restarted':0,'signals_sent':0,
        'scientific_sources_inputs_and_acceptance_changed':False,'systemd_CPUQuota_MemoryMax_changed':False,
        'historical_wall_timings_must_include_placement_change':True,'completed_unix_ns':time.time_ns()}
pin=save('RESULT.json',result)
print(json.dumps({'passed':result['passed'],'changed_processes':len(changes),'result':pin,'errors':errors}),flush=True)
os._exit(0 if result['passed']else 1)

