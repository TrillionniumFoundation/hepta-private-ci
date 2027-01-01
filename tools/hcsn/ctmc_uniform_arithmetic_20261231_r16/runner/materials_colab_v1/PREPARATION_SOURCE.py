import os,sys,time,signal,resource
START=time.monotonic()
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM})
signal.setitimer(signal.ITIMER_REAL,30)
os.sched_setaffinity(0,{2})
resource.setrlimit(resource.RLIMIT_AS,(192<<20,192<<20))
resource.setrlimit(resource.RLIMIT_CPU,(26,30))
resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
import ast,hashlib,json,runpy
from pathlib import Path
data=json.load(sys.stdin)
root=Path("/home/qian-qi/work/hcsn-audit-3c210f35677b/r16_plain_material_source_v1")
root.mkdir(mode=0o700,exist_ok=False)
rows=[]
for name,text in data["files"].items():
 path=root/name;path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
 raw=text.encode("utf-8")
 with path.open("xb") as out:
  assert out.write(raw)==len(raw);out.flush();os.fsync(out.fileno())
 assert path.read_bytes()==raw
 rows.append({"path":name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()})
builder=root/"tools/hcsn/ctmc_uniform_arithmetic_20261231_r16/runner/build_payload.py"
ast_started=time.monotonic()
ast.parse(builder.read_text(),filename=str(builder))
prep={"schema":"hepta.hcsn.r16.builder-source-preparation.v1","root":str(root),
 "files":rows,"ast_calls":1,"parsed_file":"build_payload.py","source_imports":0,
 "bootstrap_runtime_executions":0,"wrapper_runtime_executions":0,"new_scientific_calls":0,
 "ast_seconds":time.monotonic()-ast_started,"elapsed_seconds":time.monotonic()-START,
 "python":sys.version,"affinity":sorted(os.sched_getaffinity(0))}
(root/"SOURCE_PREPARATION.json").write_text(json.dumps(prep,indent=2,sort_keys=True)+"\n")
sys.argv=[str(builder),"--source-root",str(root),
 "--input","/home/qian-qi/work/hcsn-audit-3c210f35677b/hcsn-ctmc-local-time-r10-20261231-v1/science/RESULTS.json",
 "--destination","/home/qian-qi/work/hcsn-audit-3c210f35677b/r16_colab_material_v1",
 "--provider","colab_cpu600"]
runpy.run_path(str(builder),run_name="__main__")
