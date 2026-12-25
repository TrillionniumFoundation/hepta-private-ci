"""One in-process launch; limits include Python startup and frozen metadata."""
from pathlib import Path
import hashlib,json,os,resource,runpy,signal,sys
base=Path(__file__).resolve().parent
assert len(sys.argv)==2
raw=(base/"PROTOCOL_FROZEN.json").read_bytes()
assert hashlib.sha256(raw).hexdigest()==sys.argv[1]
p=json.loads(raw)
for x in p["inputs"]+[p["worker"],p["launcher"],p["method"]]:
 q=Path(x["path"]); b=q.read_bytes()
 assert q.is_file() and not q.is_symlink()
 assert len(b)==x["bytes"] and hashlib.sha256(b).hexdigest()==x["sha256"]
assert str(Path(sys.executable).resolve())==p["python"]["resolved_path"]
assert hashlib.sha256(Path(sys.executable).resolve().read_bytes()).hexdigest()==p["python"]["sha256"]
for k,v in [(resource.RLIMIT_CPU,(10,11)),(resource.RLIMIT_AS,(268435456,268435456)),(resource.RLIMIT_FSIZE,(4194304,4194304)),(resource.RLIMIT_NOFILE,(64,64)),(resource.RLIMIT_CORE,(0,0))]:
 resource.setrlimit(k,v)
os.sched_setaffinity(0,{0})
priority=os.getpriority(os.PRIO_PROCESS,0)
assert priority<=15
os.nice(15-priority)
out=Path(p["output_root"])
out.mkdir(mode=0o700,exist_ok=False)
signal.alarm(30)
sys.argv=[str(base/"stoprank.py"),str(base/"PROTOCOL_FROZEN.json"),str(out)]
runpy.run_path(str(base/"stoprank.py"),run_name="__main__")
