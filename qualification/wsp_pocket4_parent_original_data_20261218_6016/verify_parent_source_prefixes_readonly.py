"""Hash exactly the three original dataset prefixes; no model or database access."""
import hashlib,json,os,resource,signal,stat,time
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(2,2));resource.setrlimit(resource.RLIMIT_AS,(96*1024**2,96*1024**2));resource.setrlimit(resource.RLIMIT_FSIZE,(32768,32768));signal.alarm(10)
if hasattr(os,'sched_getaffinity'):os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
WALL=time.monotonic();CPU=time.process_time()
PINS=[
 ('/home/alex/.local/state/heptatrader/neuron-learning/input/EUR.USD/5152eac2d0fd46a0b1a5ef0bc506f05f-0000.jsonl',32700,'aa4667f008bd8e751308d874852a0d2ec624a25e7915cb1a2ee6b5b6fbc90733'),
 ('/home/alex/.local/state/heptatrader/neuron-learning/input/EUR.USD/c4dea75f6a7649f9a4df7d76339db083-0000.jsonl',1466163,'0c6a4ed6476d82655f77e62ade4a7615f85650e73670b287e4e687c13bedbf3a'),
 ('/home/alex/.local/state/heptatrader/paper-driver/cost-observations.jsonl',1077101,'ff598bbe29c15fe3d45bcce0922fd8db5aa45d6542277c57c85611faed863164'),
]
assert sum(x[1] for x in PINS)==2575964
def stamp(s):return [str(x) for x in (s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)]
rows=[]
for path,n,expected in PINS:
 row={'path':path,'declared_prefix_bytes':n,'expected_prefix_sha256':expected}
 try:
  p=Path(path);here=Path('/')
  for part in p.parts[1:]:
   here/=part
   if stat.S_ISLNK(here.lstat().st_mode):raise ValueError('SYMLINK_COMPONENT')
  fd=os.open(path,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
  try:
   before=os.fstat(fd);row['before_stat']=stamp(before)
   if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size<n:raise ValueError('REGULAR_SINGLE_LINK_PREFIX_REQUIRED')
   h=hashlib.sha256();count=0;last=b''
   while count<n:
    b=os.read(fd,min(65536,n-count))
    if not b:break
    count+=len(b);h.update(b);last=b[-1:]
   after=os.fstat(fd);row.update(actual_prefix_bytes=count,actual_prefix_sha256=h.hexdigest(),newline_terminated=last==b'\n',after_stat=stamp(after),file_stat_stable=stamp(before)==stamp(after))
   row['passed']=count==n and h.hexdigest()==expected and last==b'\n' and row['file_stat_stable']
  finally:os.close(fd)
 except Exception as exc:row.update(passed=False,error_type=type(exc).__name__,error=str(exc))
 rows.append(row)
out={'schema':'hepta.pocket4-original-parent-source-prefix-verification.v1','passed':all(x['passed'] for x in rows),'original_dataset_raw_sha256':'de7b1621262bf818e01402f51808fd8a7f54811ccbf1d9cdb6336325224b8fa9','prefixes':rows,'requested_prefix_bytes':2575964,'full_file_suffixes_read':False,'sqlite_queries':0,'model_forward':0,'optimizer':0,'weight_edits':0,'remote_file_writes':0,'CPU_seconds':time.process_time()-CPU,'wall_seconds':time.monotonic()-WALL}
raw=json.dumps(out,sort_keys=True);assert len(raw.encode())<=32768;print(raw,flush=True)
