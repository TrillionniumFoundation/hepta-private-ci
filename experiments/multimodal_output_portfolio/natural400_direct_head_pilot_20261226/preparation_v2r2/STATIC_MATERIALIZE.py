import ast,hashlib,json,os,sys,time,traceback,zipfile
from pathlib import Path
start=time.monotonic()
root=Path("/home/qian-qi/work/ndu-natural400-direct-head-pilot-29c21622-20261226-v2r2")
raw=sys.stdin.buffer.read(1<<20)
expected="b036eb8513b71eb82a242f899cb5ab827136f681e8e9ff0a8dc397f3423388e5"
def digest(b):return hashlib.sha256(b).hexdigest()
def write(p,b):
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 try:
  at=0
  while at<len(b):
   n=os.write(fd,memoryview(b)[at:])
   if type(n) is not int or not 0<n<=len(b)-at:raise OSError("Short/invalid metadata write")
   at+=n
  os.fsync(fd)
 finally:os.close(fd)
 if p.read_bytes()!=b:raise OSError("Metadata readback differs")
def save(p,value):write(p,(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
if digest(raw)!=expected:raise ValueError("Frozen complete input packet differs")
packet=json.loads(raw);os.umask(0o077);root.mkdir(parents=True,exist_ok=False)
try:
 write(root/"SOURCE_PACKET.original.json",raw)
 source=root/"source";source.mkdir()
 execution=source/"execution";execution.mkdir()
 source_files=packet["science_files"];executor_files=packet["executor_files"]
 ast_rows=[];allhashes={};imports=set();declared=set(n[:-3] for n in source_files if n.endswith(".py"))
 for folder,files,manifest_name,expected_sha in ((source,source_files,"SOURCE_MANIFEST.json",packet["science_manifest_sha256"]),(execution,executor_files,"EXECUTOR_MANIFEST.json",packet["executor_manifest_sha256"])):
  mraw=files[manifest_name].encode()
  if digest(mraw)!=expected_sha:raise ValueError("Manifest raw mismatch")
  manifest=json.loads(mraw)["files"]
  if set(files)!=set(manifest)|{manifest_name}:raise ValueError("Complete source membership")
  for name,text in files.items():
   if Path(name).name!=name or type(text)is not str:raise ValueError("Flat UTF8 source")
   b=text.encode();actual={"bytes":len(b),"sha256":digest(b)}
   if name!=manifest_name and actual!=manifest[name]:raise ValueError("Member identity "+name)
   write(folder/name,b);allhashes[str((folder/name).relative_to(root))]=actual
   if name.endswith(".py"):
    tree=ast.parse(text,filename=str(folder/name));compile(tree,str(folder/name),"exec")
    local_imports=set()
    for node in ast.walk(tree):
     if isinstance(node,ast.Import):local_imports.update(x.name.split(".")[0]for x in node.names)
     elif isinstance(node,ast.ImportFrom)and node.level==0 and node.module:local_imports.add(node.module.split(".")[0])
    if folder==source:
     unknown=local_imports-set(sys.stdlib_module_names)-{"numpy"}-declared
     if unknown:raise ValueError("Unmaterialized imports: "+repr(sorted(unknown)))
    ast_rows.append({"path":str((folder/name).relative_to(root)),"lines":len(text.splitlines()),"imports":sorted(local_imports),"ast":True,"compile_without_execution":True})
   elif name.endswith(".json"):json.loads(text)
 protocol=json.loads(source_files["PROTOCOL.json"])
 if len(protocol["numerical_imports"])!=len(set(protocol["numerical_imports"])) or any(n not in declared for n in protocol["numerical_imports"]):raise ValueError("Numerical import closure")
 schema_literals=[]
 for node in ast.walk(ast.parse(source_files["run_pilot.py"])):
  if isinstance(node,ast.Compare) and isinstance(node.left,ast.Subscript) and isinstance(node.left.value,ast.Name) and node.left.value.id=="protocol" and isinstance(node.left.slice,ast.Constant) and node.left.slice.value=="schema":
   if len(node.ops)!=1 or not isinstance(node.ops[0],ast.NotEq) or len(node.comparators)!=1 or not isinstance(node.comparators[0],ast.Constant):raise ValueError("Unsupported fixed schema gate")
   schema_literals.append(node.comparators[0].value)
 if schema_literals!=[protocol["schema"]]:raise ValueError("Actual AST schema admission differs from protocol")
 plan=json.loads(executor_files["PLAN_FIXED.json"])
 if plan["source_manifest"]!=packet["science_manifest_sha256"]:raise ValueError("Actual plan binding")
 if executor_files["nhp_success.py"]!=source_files["nhp_success.py"]:raise ValueError("Outer success gate bytes")
 binding=json.loads(source_files["FROZEN_C_BINDING_original.json"])
 canonical=digest(json.dumps(binding,sort_keys=True,separators=(",",":")).encode())
 if canonical!=plan["binding_canonical_sha256"]:raise ValueError("Canonical C binding")
 import difflib
 prior=Path("/home/qian-qi/work/ndu-natural400-direct-head-pilot-29c21622-20261226-v1/source")
 if not prior.is_dir():raise ValueError("Preserved actual v1 source is required for exact delta")
 deltas=[];unchanged=[];changed=[]
 for relative in sorted(allhashes):
  if relative=="SOURCE_PACKET.original.json":continue
  path=root/relative
  old=prior/Path(relative).relative_to("source")
  newraw=path.read_bytes()
  if old.is_file():
   oldraw=old.read_bytes()
   if oldraw==newraw:unchanged.append(relative)
   else:
    changed.append(relative)
    deltas.extend(difflib.unified_diff(oldraw.decode().splitlines(True),newraw.decode().splitlines(True),fromfile="v1/"+relative,tofile="v2/"+relative))
  else:
   changed.append(relative)
   deltas.extend(difflib.unified_diff([],newraw.decode().splitlines(True),fromfile="/dev/null",tofile="v2/"+relative))
 expected_py=["source/natural400_frozen_c.py"]
 if sorted(x for x in changed if x.endswith(".py"))!=expected_py:raise ValueError("Only selector Python may change")
 dependencies=json.loads(source_files["DEPENDENCIES.json"])["files"]
 unchanged_dependencies=[name for name in dependencies if (prior/name).read_bytes()==(source/name).read_bytes()]
 if len(dependencies)!=39 or len(unchanged_dependencies)!=38:raise ValueError("Exact 38 plus one dependency boundary")
 write(root/"MINIMAL_V1_TO_V2.patch","".join(deltas).encode())
 save(root/"UNCHANGED_BYTES.json",{"unchanged":unchanged,"changed_or_added":changed,"inherited_total":39,"inherited_unchanged":38,"sole_python_exception":"natural400_frozen_c.py","prior_first_failure":packet["revision"]["prior"],"new_scientific_calls":0})
 request=json.loads(executor_files["OPERATOR_REQUEST_TEMPLATE.json"])
 ownroot=Path(plan["owned_work_root"])
 if ownroot!=root or request["cwd"]!=str(root) or request["idempotency_key"]!=plan["operator_key"]:raise ValueError("Fixed request root/key")
 argv=request["args"]
 pairs={"--output":str(root/plan["output_name"]),"--publication":str(root/"ROOT_ACTUAL_PUBLICATION.json"),"--bank-root":plan["bank_root"]}
 if argv[:4]!=["-I","-S","-B",str(execution/"supervise.py")]:raise ValueError("Exact standalone supervisor argv")
 for name,value in pairs.items():
  if argv.count(name)!=1 or argv[argv.index(name)+1]!=value:raise ValueError("Fixed request argument "+name)
 if request["executable"]!=plan["python"] or request["timeout_seconds"]!=plan["resources"]["normal_operator_seconds"]:raise ValueError("Actual operator executable/time")
 if request["cpu_quota_percent"]!=plan["resources"]["cpu_percent"] or request["memory_max_bytes"]!=plan["resources"]["memory_bytes"] or request["nice"]!=plan["resources"]["nice"]:raise ValueError("Actual operator resources")
 if plan["resources"]!=protocol["resources"] or plan["bank_root"]!=protocol["input"]["bank_root"] or plan["bank_manifest_sha256"]!=protocol["input"]["bank_sha256"] or plan["binding_file"]!=protocol["input"]["binding_file"] or plan["binding_canonical_sha256"]!=protocol["input"]["binding_canonical_sha256"]:raise ValueError("Protocol/actual plan input and resource mismatch")
 if plan["environment_lock"]!={"bytes":len(source_files["ENVIRONMENT_LOCK.json"].encode()),"sha256":digest(source_files["ENVIRONMENT_LOCK.json"].encode())}:raise ValueError("Exact environment lock plan")
 if plan["result_schema"]!=protocol["profile"]+".result":raise ValueError("Result profile gate")
 for name in ("profile","input","edit","acceptance","counts","resources","numerical_imports"):
  if protocol[name]!=json.loads((prior/"PROTOCOL.json").read_bytes())[name]:raise ValueError("Original science contract changed: "+name)
 save(root/"ADMISSION_CONTRACT_STATIC_REVIEW.json",{"passed":True,"schema_literal":schema_literals,"protocol_plan_and_request_bound":True,"all_original_science_fields_unchanged":True,"one_python_exception":"natural400_frozen_c.py","new_scientific_calls":0})
 job=os.environ.get("HEPTA_RUNTIME_JOB_ID")
 result={"status":"PASSED","source_manifest":packet["science_manifest_sha256"],"executor_manifest":packet["executor_manifest_sha256"],"source_packet":{"bytes":len(raw),"sha256":digest(raw)},"files":allhashes,"python_ast_compile":ast_rows,"source_payload_count":len(source_files),"executor_payload_count":len(executor_files),"actual_python":{"path":str(Path(sys.executable).resolve()),"version":sys.version,"sha256":digest(Path(sys.executable).read_bytes())},"runtime_job_id":job,"wall_seconds":time.monotonic()-start,"new_source_imports":0,"new_numeric_or_bank_or_codec_calls":0,"new_scientific_processes":0}
 save(root/"STATIC_PREPARATION.json",result)
 archive=root/"Source_Only_Natural400_Direct_Head_Pilot_v2r2.zip"
 with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_STORED)as z:
  for path in sorted(root.rglob("*")):
   if path.is_file()and path!=archive:z.write(path,str(path.relative_to(root)))
 with zipfile.ZipFile(archive)as z:
  if z.testzip()is not None:raise ValueError("Static source archive CRC")
 archive_record={"bytes":archive.stat().st_size,"sha256":digest(archive.read_bytes())}
 receipt={"passed":True,"source":packet["science_manifest_sha256"],"executor":packet["executor_manifest_sha256"],"source_files":len(source_files),"executor_files":len(executor_files),"python_ast_compile":len(ast_rows),"archive":archive_record,"runtime_job_id":job,"wall_seconds":time.monotonic()-start,"new_scientific_calls":0}
 save(root/"STATIC_RECEIPT.json",receipt);print(json.dumps(receipt,sort_keys=True))
except BaseException as error:
 failure={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc(),"new_scientific_calls":0}
 try:save(root/"STATIC_FAILURE.json",failure)
 except BaseException:pass
 raise
