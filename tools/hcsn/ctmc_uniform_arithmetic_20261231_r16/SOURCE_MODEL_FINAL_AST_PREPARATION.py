import os,sys,time,signal,resource
START=time.monotonic()
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM})
signal.setitimer(signal.ITIMER_REAL,15)
os.sched_setaffinity(0,{2})
resource.setrlimit(resource.RLIMIT_AS,(192<<20,192<<20))
resource.setrlimit(resource.RLIMIT_CPU,(10,12))
resource.setrlimit(resource.RLIMIT_FSIZE,(16<<20,16<<20))
import ast,difflib,hashlib,json
from pathlib import Path
data=json.load(sys.stdin)
root=Path("/home/qian-qi/work/hcsn-audit-3c210f35677b/r16_manifest_source_38bd_prefix_v1")
root.mkdir(mode=0o700,exist_ok=False)
def save(path,raw):
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb") as out:
  assert out.write(raw)==len(raw);out.flush();os.fsync(out.fileno())
 assert path.read_bytes()==raw
rows=[]
parsed=[]
for relative,text in data["files"].items():
 path=root/relative
 raw=text.encode("utf-8")
 save(path,raw)
 digest=hashlib.sha256(raw).hexdigest()
 if relative in data["expected_unchanged"]:assert digest==data["expected_unchanged"][relative]
 if relative in data["parse"]:
  ast.parse(raw,filename=relative);parsed.append(relative)
 rows.append({"path":relative,"bytes":len(raw),"sha256":digest})
assert set(parsed)==set(data["parse"]) and len(parsed)==2
directory=root/"tools/hcsn/ctmc_uniform_arithmetic_20261231_r16"
manifest={"schema":"hepta.hcsn.r16.source-manifest.v1","request_id":"hcsn-ctmc-uniform-arithmetic-r16-20261231-v1","files":rows,
 "source_commit_before_prefix_fix":"38bdbe9cae8d8263ad3772ee9353f4e6877d48c2",
 "revision":"Only pre-register each uniform-bound attempt and preserve each completed bound; scientific formulas, counts, inputs and gates unchanged"}
manifest_text=json.dumps(manifest,indent=2,sort_keys=True)+"\n"
save(directory/"SOURCE_MANIFEST.json",manifest_text.encode())
old=data["before_qualify"];new=data["files"][data["parse"][0]]
diff="".join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile="38bdbe9/qualify.py",tofile="prefix-fix/qualify.py"))
save(directory/"BOUND_PREFIX_REVISION.diff",diff.encode())
receipt={"schema":"hepta.hcsn.r16.final-api-driver-ast.v1","accepted":True,"source_commit_before_fix":"38bdbe9cae8d8263ad3772ee9353f4e6877d48c2",
 "files":rows,"ast_parsed_files":parsed,"ast_parse_calls":2,"other_source_action":"hash only; no repeated old bounds AST",
 "manifest":{"bytes":len(manifest_text.encode()),"sha256":hashlib.sha256(manifest_text.encode()).hexdigest()},
 "revision":{"old_sha256":hashlib.sha256(old.encode()).hexdigest(),"new_sha256":hashlib.sha256(new.encode()).hexdigest(),"bytes":len(diff.encode())},
 "new_imported_scientific_modules":0,"derive_calls":0,"new_poisson_tables":0,"new_matrix_powers":0,"new_ODE_solves":0,
 "elapsed_seconds":time.monotonic()-START,"python":sys.version,"resources":{"affinity":sorted(os.sched_getaffinity(0)),"AS":resource.getrlimit(resource.RLIMIT_AS),"CPU":resource.getrlimit(resource.RLIMIT_CPU),"FSIZE":resource.getrlimit(resource.RLIMIT_FSIZE)}}
text=json.dumps(receipt,indent=2,sort_keys=True)+"\n"
save(directory/"SOURCE_MODEL_FINAL_AST_HASH.json",text.encode())
print(json.dumps({"receipt":receipt,"manifest_text":manifest_text,"diff_text":diff,"receipt_text":text,"root":str(root)},sort_keys=True),flush=True)
