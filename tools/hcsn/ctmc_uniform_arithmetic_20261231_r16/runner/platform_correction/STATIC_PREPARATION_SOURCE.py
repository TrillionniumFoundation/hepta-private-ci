import os,sys,time,signal,resource
START=time.monotonic()
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM})
signal.setitimer(signal.ITIMER_REAL,15)
os.sched_setaffinity(0,{2})
resource.setrlimit(resource.RLIMIT_AS,(192<<20,192<<20))
resource.setrlimit(resource.RLIMIT_CPU,(10,12))
resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
import ast,hashlib,json
from pathlib import Path
data=json.load(sys.stdin)
root=Path("/home/qian-qi/work/hcsn-audit-3c210f35677b/r16_runner_source_v2_no_platform")
root.mkdir(mode=0o700,exist_ok=False)
rows={}
for name,text in data["files"].items():
 raw=text.encode()
 with (root/name).open("xb") as out:
  assert out.write(raw)==len(raw);out.flush();os.fsync(out.fileno())
 assert (root/name).read_bytes()==raw
 rows[name]={"path":name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
ast.parse(data["files"]["run_isolated.py"],filename="run_isolated.py")
manifest={"schema":"hepta.hcsn.r16.runner-manifest.v1",
 "request_id":"hcsn-ctmc-uniform-arithmetic-r16-20261231-v1",
 "science_commit":"e793d03d54cda792fd7f1e3da968bb2ba7a1db3f",
 "source_manifest_sha256":"d393776a3b3eb8752e92d2d41a5227745992ba3cbc03893a772c85ae99179ee4",
 "runner":rows["run_isolated.py"],"resource_contract":rows["RESOURCE_CONTRACT_ZH.md"],
 "limits":{"whole_program_seconds":60,"complete_scientific_entry_seconds":30,
  "address_space_bytes":192<<20,"CPU":[45,50],"FSIZE":4<<20,"scientific_file_bytes":(3<<20)-8192,
  "scientific_total_bytes":30<<20,"archive_parts":12,"archive_part_bytes":3<<20,
  "archive_total_bytes":31<<20,"ordinary_input_bytes":3738658,"subprocesses":0}}
manifest_text=json.dumps(manifest,indent=2,sort_keys=True)+"\n"
(root/"RUNNER_MANIFEST.json").write_text(manifest_text)
assert (root/"RUNNER_MANIFEST.json").read_text()==manifest_text
receipt={"schema":"hepta.hcsn.r16.runner-static-preparation.v1","accepted":True,"files":rows,"supersedes_static_preparation_only":"da494d142a3981dd318adad55894b3bb6bc44374","change":"replace platform.platform with sys.platform and os.uname five fields",
 "manifest":{"bytes":len(manifest_text.encode()),"sha256":hashlib.sha256(manifest_text.encode()).hexdigest()},
 "ast_parse_calls":1,"parsed_file":"run_isolated.py","wrapper_runtime_executions":0,
 "source_imports":0,"numerical_qualification_executions":0,"new_poisson_tables":0,"new_ODE_solves":0,
 "elapsed_seconds":time.monotonic()-START,"python":sys.version,
 "resources":{"affinity":sorted(os.sched_getaffinity(0)),"AS":resource.getrlimit(resource.RLIMIT_AS),
 "CPU":resource.getrlimit(resource.RLIMIT_CPU),"FSIZE":resource.getrlimit(resource.RLIMIT_FSIZE)}}
receipt_text=json.dumps(receipt,indent=2,sort_keys=True)+"\n"
(root/"STATIC_PREPARATION.json").write_text(receipt_text)
print(json.dumps({"root":str(root),"receipt":receipt,"receipt_text":receipt_text,
 "manifest_text":manifest_text},sort_keys=True),flush=True)
