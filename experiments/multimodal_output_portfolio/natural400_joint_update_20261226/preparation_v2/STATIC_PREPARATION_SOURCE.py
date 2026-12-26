"""Create-only source materialization and AST/compile; never import the candidate."""
import ast,difflib,hashlib,json,os,pathlib,sys,time,traceback,zipfile
START=time.monotonic()
BASE=pathlib.Path("/home/qian-qi/work/ndu-natural400-joint-one-update-29c21622-20261226-v2")
SOURCE=BASE/"frozen_source"
OLD=pathlib.Path("/home/qian-qi/work/ndu-natural400-joint-one-update-29c21622-20261226-v1/first_training_v1/source")
def sha(b):return hashlib.sha256(b).hexdigest()
def dump(v):return (json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
def write(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open("xb",buffering=0) as f:
  v=memoryview(b)
  while v:
   n=f.write(v)
   if type(n)is not int or not 0<n<=len(v):raise OSError("metadata short write")
   v=v[n:]
  os.fsync(f.fileno())
 if p.read_bytes()!=b:raise OSError("metadata readback")
def rec(b):return {"bytes":len(b),"sha256":sha(b)}
def val(n):
 if isinstance(n,ast.Constant):return n.value
 if isinstance(n,(ast.List,ast.Tuple)):return [val(x) for x in n.elts]
 if isinstance(n,ast.Dict):return {val(k):val(v) for k,v in zip(n.keys,n.values)}
 if isinstance(n,ast.BinOp):
  a,b=val(n.left),val(n.right)
  if type(a)is not int or type(b)is not int:raise ValueError("integer-only metadata expression")
  if isinstance(n.op,ast.Add):return a+b
  if isinstance(n.op,ast.Sub):return a-b
  if isinstance(n.op,ast.LShift):return a<<b
 raise ValueError("not a bounded metadata literal")
def constant(text,name):
 for n in ast.parse(text).body:
  if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in n.targets):return val(n.value)
 raise ValueError("missing constant "+name)
def run():
 envelope=json.loads(sys.stdin.buffer.read());raw=envelope["source_packet"].encode()
 if sha(raw)!="9b0e899ca4b9271f480e460ff677373fc587b61585c12a8024ba9a0af262c3e1":raise ValueError("original packet")
 packet=json.loads(raw);BASE.mkdir(exist_ok=False);SOURCE.mkdir()
 write(BASE/"SOURCE_PACKET.original.json",raw)
 write(BASE/"STATIC_PREPARATION_SOURCE.py",envelope["preparation_source"].encode())
 write(BASE/"STATIC_INTENT.json",dump({"job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
 "scope":"source-only AST/compile/hash/archive, no task imports",
 "source_manifest":"6f19e6511b235f2c2456422f8c475a6e346afcb8c2c35acac2b25d2a4aad6a39",
 "executor_manifest":"a854ae11ef50fe11f9ea2a34f5cf3d435cfbdf2980d23a4c0b946276e6a5ed6d"}))
 files={**packet["science_files"],**{"execution/"+k:v for k,v in packet["executor_files"].items()}}
 identities={};python=[]
 for name,text in files.items():
  p=SOURCE/name;b=text.encode();write(p,b);identities[name]=rec(b)
  if name.endswith(".py"):
   tree=ast.parse(text,filename=name);compile(tree,name,"exec");python.append(name)
  elif name.endswith(".json"):json.loads(b)
 for dirname,mf,expected in (("", "SOURCE_MANIFEST.json","6f19e6511b235f2c2456422f8c475a6e346afcb8c2c35acac2b25d2a4aad6a39"),("execution/","EXECUTOR_MANIFEST.json","a854ae11ef50fe11f9ea2a34f5cf3d435cfbdf2980d23a4c0b946276e6a5ed6d")):
  b=files[dirname+mf].encode()
  if sha(b)!=expected:raise ValueError("manifest identity")
  m=json.loads(b)["files"]
  for name,row in m.items():
   if identities[dirname+name]!=row:raise ValueError("member bytes "+name)
 oldraw=(OLD/"SOURCE_MANIFEST.json").read_bytes()
 if sha(oldraw)!="53bc2826bb9ed8f0eb13dd98e74acb7ce85742f6aebacc190cdf593186944141":raise ValueError("original actual source")
 oldmf=json.loads(oldraw)["files"];olds={}
 for name,entry in oldmf.items():
  b=(OLD/name).read_bytes()
  if rec(b)!=entry:raise ValueError("original source member "+name)
  olds[name]=b.decode()
 changed=[];same=[];patch=[]
 for name,text in packet["science_files"].items():
  before=olds.get(name,"")
  if name in olds and text==before:
   if name.endswith(".py"):same.append(name)
  elif name!="SOURCE_MANIFEST.json":
   changed.append(name)
   patch.extend(difflib.unified_diff(before.splitlines(True),text.splitlines(True),fromfile="v1/science/"+name,tofile="v2/science/"+name))
 expected_python={"n4_retention.py","n4_return_pack.py","natural400_runtime.py","run_first_training.py","qualify_capacity.py"}
 if {n for n in changed if n.endswith(".py")}!=expected_python:raise ValueError("changed Python scope")
 s=packet["science_files"];e=packet["executor_files"]
 for name,text in e.items():
  if name=="EXECUTOR_MANIFEST.json":continue
  before=(OLD.parent/"executor"/name).read_text()
  if name.endswith(".py") and name!="supervise.py" and text!=before:raise ValueError("executor scope")
  patch.extend(difflib.unified_diff(before.splitlines(True),text.splitlines(True),fromfile="v1/execution/"+name,tofile="v2/execution/"+name))
 proto=json.loads(s["PROTOCOL.json"]);plan=json.loads(e["PLAN_FIXED.json"]);r=proto["resources"]
 oldproto=json.loads(olds["PROTOCOL.json"])
 for name in oldproto:
  if name not in ("status","resources","retention","operator_key","output_name") and oldproto[name]!=proto[name]:raise ValueError("scientific protocol changed "+name)
 for name in ("resources","pure_case_names","expected_calls","expected_measured","expected_bank_reads","bank_manifest_sha256","operator_key","output_name","automatic_retry"):
  if proto[name]!=plan[name]:raise ValueError("protocol/plan "+name)
 if constant(s["natural400_runtime.py"],"LIMITS")!=r["child_limits"]:raise ValueError("runtime limits")
 if constant(s["n4_retention.py"],"TAIL_EVENT_RESERVE")!=r["post_cap_administrative_event_reserve_bytes"]:raise ValueError("tail")
 if constant(s["n4_return_pack.py"],"MAX_LOG")!=r["reader_total_file_cap_bytes"]:raise ValueError("reader")
 if r["reader_total_file_cap_bytes"]!=r["recorder_raw_cap_bytes"]+(64<<20)+r["post_cap_administrative_event_reserve_bytes"]:raise ValueError("byte arithmetic")
 for text,wanted in ((s["run_first_training.py"],r["science_zip_cap_bytes"]),(e["supervise.py"],r["outer_zip_cap_bytes"])):
  caps=[val(n.args[2]) for n in ast.walk(ast.parse(text)) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=="preserve"]
  if caps!=[wanted]:raise ValueError("actual archive literal")
 cases=constant(s["qualify_capacity.py"],"CASES")
 if cases!=json.loads(s["CAPACITY_PURE_PLAN.json"])["cases"] or len(cases)!=4:raise ValueError("fixed pure cases")
 if proto["schema"] not in s["run_first_training.py"]:raise ValueError("runner schema")
 for k,v in packet["handoff_files"].items():write(BASE/k,v.encode())
 write(BASE/"FULL_V1_TO_V2.patch","".join(patch).encode())
 report={"schema":"natural400.joint-capacity-v2.static-preparation","passed":True,
 "files":identities,"python_ast_compile_only":python,"python_count":len(python),
 "unchanged_original_science_python":same,"changed_science":changed,
 "source_members":len(packet["science_files"]),"executor_members":len(packet["executor_files"]),
 "scientific_protocol_unchanged":True,"runtime_plan_reader_archive_limits_consistent":True,
 "fixed_pure_cases":cases,"models":0,"bank_reads":0,"qualification_runs":0,"source_imports":0,
 "job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),"python_executable":str(pathlib.Path(sys.executable).resolve()),
 "python_sha256":sha(pathlib.Path(sys.executable).read_bytes()),"wall_seconds":time.monotonic()-START}
 write(BASE/"STATIC_PREPARATION.json",dump(report))
 z=BASE/"SOURCE_AND_STATIC.original.zip"
 with zipfile.ZipFile(z,"x",compression=zipfile.ZIP_STORED,allowZip64=True) as f:
  for p in sorted(BASE.rglob("*")):
   if p.is_file() and p!=z:f.write(p,str(p.relative_to(BASE)))
 with zipfile.ZipFile(z) as f:
  if f.testzip() is not None:raise ValueError("source ZIP CRC")
  for n in f.namelist():
   if f.read(n)!=(BASE/n).read_bytes():raise ValueError("source ZIP member")
 receipt={"passed":True,"source_manifest":"6f19e6511b235f2c2456422f8c475a6e346afcb8c2c35acac2b25d2a4aad6a39",
 "executor_manifest":"a854ae11ef50fe11f9ea2a34f5cf3d435cfbdf2980d23a4c0b946276e6a5ed6d",
 "static_report":rec((BASE/"STATIC_PREPARATION.json").read_bytes()),"archive":rec(z.read_bytes()),
 "archive_path":str(z),"python_count":len(python),"source_imports":0,"models":0,"qualification_runs":0}
 write(BASE/"STATIC_RECEIPT.json",dump(receipt));print(json.dumps(receipt))
try:run()
except BaseException as e:
 if BASE.exists():
  try:write(BASE/"STATIC_FAILURE.json",dump({"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}))
  except BaseException:pass
 raise
