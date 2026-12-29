import ast, hashlib, json, os, platform, sys, time, traceback, zipfile
from pathlib import Path
START=time.monotonic()
BASE=Path("/home/qian-qi/work/ndu-saved-generator-policy-29c21622-20261225-v1")
BASE.mkdir(parents=True,exist_ok=False)
ROOT=BASE/"source"
ROOT.mkdir()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def enc(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
def write(path,raw):
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb",buffering=0) as f:
  view=memoryview(raw)
  while view:
   n=f.write(view)
   if type(n)is not int or not 0<n<=len(view):raise OSError("Incomplete static write")
   view=view[n:]
  os.fsync(f.fileno())
 if path.read_bytes()!=raw:raise OSError("Static readback differs")
def identity(path):return {"bytes":path.stat().st_size,"sha256":sha(path.read_bytes())}
job=os.environ.get("HEPTA_RUNTIME_JOB_ID")
errors=[];rows=[];result=None;archive=None
try:
 raw=sys.stdin.buffer.read()
 write(BASE/"SOURCE_PACKET.original.json",raw)
 p=json.loads(raw)
 if p["schema"]!="hepta.full885.saved-policy-source-packet.v1" or p["science_executions"]!=0:raise ValueError("Wrong static packet")
 sm=p["science_files"]["SOURCE_MANIFEST.json"].encode()
 em=p["execution_files"]["EXECUTOR_MANIFEST.json"].encode()
 if sha(sm)!=p["science_manifest"]["sha256"] or sha(em)!=p["executor_manifest"]["sha256"]:raise ValueError("Manifest identity differs")
 for group,prefix,manifest_name in ((p["science_files"],"", "SOURCE_MANIFEST.json"),(p["execution_files"],"execution","EXECUTOR_MANIFEST.json")):
  declared=json.loads(group[manifest_name])["files"]
  if set(group)!=set(declared)|{manifest_name}:raise ValueError("Complete source member set differs")
  for name,text in group.items():
   rel=Path(name)
   if rel.is_absolute() or ".." in rel.parts or rel.as_posix()!=name:raise ValueError("Unsafe source path")
   data=text.encode()
   if name in declared and (len(data)!=declared[name]["bytes"] or sha(data)!=declared[name]["sha256"]):raise ValueError("Source byte identity differs")
   path=ROOT/prefix/rel
   write(path,data)
   rows.append({"path":path.relative_to(ROOT).as_posix(),**identity(path)})
 python=[]
 for row in rows:
  path=ROOT/row["path"]
  if path.suffix==".py":
   tree=ast.parse(path.read_text(),filename=str(path))
   compile(tree,str(path),"exec")
   python.append({"path":row["path"],"lines":len(path.read_text().splitlines()),"ast":True,"compile_without_import":True})
  elif path.suffix==".json":json.loads(path.read_bytes())
 result={"passed":True,"source_manifest":p["science_manifest"],"executor_manifest":p["executor_manifest"],"source_members":rows,"python":python,
  "python_implementation":platform.python_implementation(),"python_version":platform.python_version(),"executable":sys.executable,
  "executable_sha256":sha(Path(sys.executable).resolve().read_bytes()),"captured_runtime_job":job,"current_runtime_job":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
  "candidate_imports":0,"model_calls":0,"coefficient_calls":0,"implicit_calls":0,"qualification_runs":0,"original_input_reads":0,
  "wall_seconds":time.monotonic()-START}
 if result["captured_runtime_job"]!=result["current_runtime_job"]:raise ValueError("Static runtime identity changed")
 write(BASE/"STATIC_PREPARATION.json",enc(result))
except BaseException as e:
 errors.append({"error":repr(e),"traceback":traceback.format_exc()})
 try:write(BASE/"STATIC_FAILURE.json",enc(errors[-1]))
 except BaseException as x:errors.append({"retention_error":repr(x)})
finally:
 process={"passed":result is not None and not errors,"errors":list(errors),"captured_runtime_job":job,"current_runtime_job":os.environ.get("HEPTA_RUNTIME_JOB_ID"),"wall_seconds":time.monotonic()-START}
 try:write(BASE/"STATIC_PROCESS.json",enc(process))
 except BaseException as e:errors.append({"phase":"process","error":repr(e)})
 try:
  members={x.relative_to(BASE).as_posix():identity(x) for x in sorted(BASE.rglob("*")) if x.is_file()}
  write(BASE/"STATIC_FILE_MANIFEST.json",enc({"files":members,"errors":list(errors)}))
 except BaseException as e:errors.append({"phase":"manifest","error":repr(e)})
 try:
  archive=BASE/"SOURCE_STATIC.original.zip"
  with zipfile.ZipFile(archive,"x",zipfile.ZIP_DEFLATED) as z:
   for name in ("SOURCE_PACKET.original.json","STATIC_PREPARATION.json","STATIC_FAILURE.json","STATIC_PROCESS.json","STATIC_FILE_MANIFEST.json"):
    path=BASE/name
    if path.is_file():z.write(path,name)
   for path in sorted(ROOT.rglob("*")):
    if path.is_file():z.write(path,path.relative_to(BASE).as_posix())
  with zipfile.ZipFile(archive) as z:
   if z.testzip() is not None:raise ValueError("Static ZIP CRC failed")
  archive={"path":str(archive),**identity(archive)}
 except BaseException as e:errors.append({"phase":"archive","error":repr(e)})
 summary={"passed":result is not None and not errors,"errors":errors,"source_root":str(ROOT),"source_members":len(rows),"python_files":len(result["python"]) if result else None,"archive":archive,"science_calls":0}
 try:write(BASE/"STATIC_HANDOFF.json",enc(summary))
 except BaseException as e:errors.append({"phase":"handoff","error":repr(e)})
 print(json.dumps(summary),flush=True)
raise SystemExit(0 if result is not None and not errors else 1)
