"""One local metadata preparation; inherited external timeout is 90 seconds."""
import hashlib,json,os,resource,runpy,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
SOURCE_SHA='5d52a27255dcf0479815cbbce8c72d861a4b30257156de6768501f7d80114d0b'
os.umask(0o077)
for key,limit in [(resource.RLIMIT_CPU,(60,61)),(resource.RLIMIT_AS,(1<<30,1<<30)),(resource.RLIMIT_FSIZE,(4<<20,4<<20)),(resource.RLIMIT_CORE,(0,0))]:resource.setrlimit(key,limit)
os.nice(15);os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
assert hashlib.sha256((ROOT/'prepare_v4.py').read_bytes()).hexdigest()==SOURCE_SHA
def save(name,value):
    with (ROOT/name).open('x') as f:json.dump(value,f,sort_keys=True);f.write('\n');f.flush();os.fsync(f.fileno())
start,cpu=time.monotonic(),time.process_time()
save('PREPARATION_START.json',dict(source_sha256=SOURCE_SHA,CPU=[60,61],AS=1<<30,FSIZE=4<<20,external_GNU_timeout_KILL=90,new_provider_calls=0))
state='FAILED'
try:
    runpy.run_path(str(ROOT/'prepare_v4.py'),run_name='__main__');state='COMPLETED'
finally:
    save('PREPARATION_END.json',dict(state=state,wall_seconds_before_write=time.monotonic()-start,cpu_seconds_before_write=time.process_time()-cpu,new_Actor=0,new_LP=0,new_DP=0,new_provider_calls=0))
