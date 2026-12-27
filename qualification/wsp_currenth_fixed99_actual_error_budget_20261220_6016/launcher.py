"""One exact fixed99 replay, with frozen input identities and in-process limits."""
from pathlib import Path
import hashlib,json,os,resource,runpy,signal,sys
base=Path(__file__).resolve().parent
assert len(sys.argv)==2
raw=(base/"PROTOCOL_FROZEN.json").read_bytes()
assert hashlib.sha256(raw).hexdigest()==sys.argv[1]
p=json.loads(raw)
for role in ("worker","launcher","method","review"):
 x=p[role];q=Path(x["path"]);b=q.read_bytes()
 assert not q.is_symlink() and len(b)==x["bytes"] and hashlib.sha256(b).hexdigest()==x["sha256"]
assert str(Path(sys.executable).resolve())==p["python"]["resolved_path"]
assert hashlib.sha256(Path(sys.executable).resolve().read_bytes()).hexdigest()==p["python"]["sha256"]
for kind,value in [(resource.RLIMIT_CPU,(10,11)),(resource.RLIMIT_AS,(268435456,268435456)),(resource.RLIMIT_FSIZE,(4194304,4194304)),(resource.RLIMIT_NOFILE,(64,64)),(resource.RLIMIT_CORE,(0,0))]:
 resource.setrlimit(kind,value)
os.sched_setaffinity(0,{0})
priority=os.getpriority(os.PRIO_PROCESS,0)
assert priority<=15
os.nice(15-priority)
def audit(event,args):
 if event.startswith(("socket.","subprocess.")) or event in ("os.system","os.fork","os.forkpty","os.posix_spawn","os.exec"):
  raise RuntimeError("extra network/process forbidden")
 if event=="import" and args[0].split(".")[0] in ("numpy","scipy","torch","google","colab_cli","kaggle"):
  raise RuntimeError("scientific or cloud package forbidden")
sys.addaudithook(audit)
out=Path(p["output_root"]);out.mkdir(mode=0o700,exist_ok=False);os.chdir(out)
signal.alarm(30)
sys.argv=[p["worker"]["path"],str(base/"PROTOCOL_FROZEN.json"),sys.argv[1],p["input_root"]]
runpy.run_path(p["worker"]["path"],run_name="__main__")
