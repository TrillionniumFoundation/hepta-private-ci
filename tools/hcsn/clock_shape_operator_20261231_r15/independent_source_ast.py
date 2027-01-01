import ast,hashlib,json,os,platform,resource,sys,time
from pathlib import Path
began=time.monotonic()
sources=json.load(sys.stdin)
out=Path.home()/"work/hcsn-audit-3c210f35677b/independent_source_ast_e968_08e8_v1"
out.mkdir(parents=True,exist_ok=False)
record={"schema":"hepta.hcsn.independent-source-ast.v1","accepted":False,"python":platform.python_version(),"affinity":sorted(os.sched_getaffinity(0)),"model_imports":0,"scientific_calls":0,"files":{},"failures":[]}
try:
 unified=[line.split(":",2)[2] for line in Path("/proc/self/cgroup").read_text().splitlines() if line.startswith("0::")]
 if len(unified)!=1:raise RuntimeError("Unified cgroup required")
 group=Path("/sys/fs/cgroup")/unified[0].lstrip("/")
 record["actual_limits"]={"memory_max":(group/"memory.max").read_text().strip(),"cpu_max":(group/"cpu.max").read_text().split()}
 limits=record["actual_limits"]
 if limits["memory_max"]!="134217728" or limits["cpu_max"]!=["100000","100000"] or record["affinity"]!=[1]:raise RuntimeError("Fixed short AST limits differ")
 for name,row in sources.items():
  raw=row["text"].encode("utf-8")
  identity={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest(),"source_commit":row["commit"],"ast_parsed":False}
  record["files"][name]=identity
  if len(raw)!=row["expected_bytes"] or identity["git_blob"]!=row["git_blob"]:raise ValueError("Fixed source identity differs")
  if row.get("expected_sha256") and identity["sha256"]!=row["expected_sha256"]:raise ValueError("Fixed source SHA differs")
  ast.parse(row["text"],filename=name)
  identity["ast_parsed"]=True
 record["accepted"]=True
except BaseException as exc:
 record["failures"].append({"type":type(exc).__name__,"message":str(exc)})
finally:
 record["elapsed_seconds"]=time.monotonic()-began
 record["maxrss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
 if record["elapsed_seconds"]>10:record["accepted"]=False
 text=json.dumps(record,indent=2)+"\n"
 (out/"RESULT.json").write_text(text)
 print(text,flush=True)
raise SystemExit(0 if record["accepted"] else 1)
