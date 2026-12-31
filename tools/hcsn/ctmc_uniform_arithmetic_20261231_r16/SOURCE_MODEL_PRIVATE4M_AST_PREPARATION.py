import os,sys,time,signal,resource
START=time.monotonic()
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM})
signal.setitimer(signal.ITIMER_REAL,15)
os.sched_setaffinity(0,{2})
resource.setrlimit(resource.RLIMIT_AS,(192<<20,192<<20))
resource.setrlimit(resource.RLIMIT_CPU,(10,12))
resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
import ast,difflib,hashlib,json
from pathlib import Path
data=json.load(sys.stdin);root=Path("/home/qian-qi/work/hcsn-audit-3c210f35677b/r16_source_private4m_v1")
root.mkdir(mode=0o700,exist_ok=False)
def save(path,raw):
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb") as f:
  assert f.write(raw)==len(raw);f.flush();os.fsync(f.fileno())
 assert path.read_bytes()==raw
rows=[];parsed=[]
for relative,text in data["files"].items():
 raw=text.encode();save(root/relative,raw);h=hashlib.sha256(raw).hexdigest()
 if relative in data["unchanged"]:assert h==data["unchanged"][relative]
 if relative==data["driver"]:ast.parse(raw,filename=relative);parsed.append(relative)
 rows.append({"path":relative,"bytes":len(raw),"sha256":h})
assert len(parsed)==1
base=root/"tools/hcsn/ctmc_uniform_arithmetic_20261231_r16"
manifest={"schema":"hepta.hcsn.r16.source-manifest.v1","request_id":"hcsn-ctmc-uniform-arithmetic-r16-20261231-v1","files":rows,
 "source_commit_before_resource_fix":"25e22b1d40da4c72581a11e4bdbff4429f2eb02d",
 "revision":"Formal private CPU600 FSIZE 4MiB; prior per-grid bound-prefix fix retained; no mathematical/operation/gate changes"}
manifest_text=json.dumps(manifest,indent=2,sort_keys=True)+"\n";save(base/"SOURCE_MANIFEST.json",manifest_text.encode())
diff=""
for name,before in data["before"].items():
 diff+="".join(difflib.unified_diff(before.splitlines(True),data["files"][name].splitlines(True),fromfile="25e22/"+name,tofile="private4m/"+name))
save(base/"RESOURCE_CONTRACT_REVISION.diff",diff.encode())
r={"schema":"hepta.hcsn.r16.private4m-ast-hash.v1","accepted":True,"files":rows,
 "ast_parsed_files":parsed,"ast_parse_calls":1,"unchanged_API_bounds_and_R5":"Hash only; prior AST records retained",
 "manifest":{"bytes":len(manifest_text.encode()),"sha256":hashlib.sha256(manifest_text.encode()).hexdigest()},
 "revision":{"bytes":len(diff.encode()),"sha256":hashlib.sha256(diff.encode()).hexdigest()},
 "new_imported_scientific_modules":0,"derive_calls":0,"new_poisson_tables":0,"new_matrix_powers":0,"new_ODE_solves":0,
 "elapsed_seconds":time.monotonic()-START,"python":sys.version,
 "resources":{"affinity":sorted(os.sched_getaffinity(0)),"AS":resource.getrlimit(resource.RLIMIT_AS),"CPU":resource.getrlimit(resource.RLIMIT_CPU),"FSIZE":resource.getrlimit(resource.RLIMIT_FSIZE)}}
receipt_text=json.dumps(r,indent=2,sort_keys=True)+"\n";save(base/"SOURCE_MODEL_PRIVATE4M_AST_HASH.json",receipt_text.encode())
print(json.dumps({"root":str(root),"receipt":r,"receipt_text":receipt_text,"manifest_text":manifest_text,"diff_text":diff},sort_keys=True),flush=True)
