import ast,hashlib,json,os,sys,time,traceback,zipfile
from pathlib import Path
start=time.monotonic()
root=Path("/home/qian-qi/work/ndu-natural400-online-prefix-29c21622-20261226-v1")
raw=sys.stdin.buffer.read(1<<20)
expected="3fbe6b5c26ee23450ba64369574c5641449b8f308f4ec580a0e2e2622d90391d"
def digest(b):return hashlib.sha256(b).hexdigest()
def write(p,b):
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 try:
  at=0
  while at<len(b):
   n=os.write(fd,memoryview(b)[at:])
   if type(n)is not int or not 0<n<=len(b)-at:raise OSError("Short metadata write")
   at+=n
  os.fsync(fd)
 finally:os.close(fd)
 if p.read_bytes()!=b:raise OSError("Metadata readback differs")
def save(p,value):write(p,(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
if digest(raw)!=expected:raise ValueError("Frozen complete packet differs")
packet=json.loads(raw);os.umask(0o077);root.mkdir(parents=True,exist_ok=False)
try:
 write(root/"SOURCE_PACKET.original.json",raw)
 source=root/"source";source.mkdir();execution=source/"execution";execution.mkdir()
 sf=packet["science_files"];ef=packet["executor_files"]
 declared={n[:-3]for n in sf if n.endswith(".py")};rows=[];trees={};allhashes={}
 for folder,files,mname,mrec in ((source,sf,"SOURCE_MANIFEST.json",packet["source_manifest"]),(execution,ef,"EXECUTOR_MANIFEST.json",packet["executor_manifest"])):
  mb=files[mname].encode();mf=json.loads(mb)["files"]
  if {"bytes":len(mb),"sha256":digest(mb)}!=mrec or set(files)!=set(mf)|{mname}:raise ValueError("Manifest binding")
  if len(mf)>64 or sum(r["bytes"]for r in mf.values())>1048576:raise ValueError("Original source cap")
  for name,text in files.items():
   if Path(name).name!=name or type(text)is not str:raise ValueError("Flat UTF8 member")
   b=text.encode();record={"bytes":len(b),"sha256":digest(b)}
   if name!=mname and record!=mf[name]:raise ValueError("Member differs "+name)
   write(folder/name,b);rel=str((folder/name).relative_to(root));allhashes[rel]=record
   if name.endswith(".py"):
    tree=ast.parse(text,filename=str(folder/name));compile(tree,str(folder/name),"exec");local=set()
    for node in ast.walk(tree):
     if isinstance(node,ast.Import):local.update(x.name.split(".")[0]for x in node.names)
     elif isinstance(node,ast.ImportFrom)and node.level==0 and node.module:local.add(node.module.split(".")[0])
    available=declared if folder==source else {n[:-3]for n in ef if n.endswith(".py")}
    unknown=local-set(sys.stdlib_module_names)-({"numpy"}if folder==source else set())-available
    if unknown:raise ValueError("Missing imports "+rel+":"+repr(sorted(unknown)))
    rows.append({"path":rel,"lines":len(text.splitlines()),"imports":sorted(local),"ast":True,"compile_without_execution":True});trees[rel]=tree
   elif name.endswith(".json"):json.loads(text)
 protocol=json.loads(sf["PROTOCOL.json"]);plan=json.loads(ef["PLAN_FIXED.json"]);request=json.loads(ef["OPERATOR_REQUEST_TEMPLATE.json"])
 literals=[]
 for node in ast.walk(trees["source/run_online_qualification.py"]):
  if isinstance(node,ast.Compare)and isinstance(node.left,ast.Subscript)and isinstance(node.left.value,ast.Name)and node.left.value.id=="protocol"and isinstance(node.left.slice,ast.Constant)and node.left.slice.value=="schema":
   literals.append(node.comparators[0].value)
 if literals!=[protocol["schema"]]or plan["protocol_schema"]!=protocol["schema"]:raise ValueError("Actual schema admission")
 if plan["source_manifest"]!=packet["source_manifest"]["sha256"]or plan["resources"]!=protocol["resources"]:raise ValueError("Plan source/resource")
 for field in ("binding_file","binding_canonical_sha256","C_source_manifest"):
  if plan[field]!=protocol["input"][field]:raise ValueError("Input plan "+field)
 binding=json.loads(sf["FROZEN_C_BINDING_original.json"])
 if digest(json.dumps(binding,sort_keys=True,separators=(",",":")).encode())!=plan["binding_canonical_sha256"]:raise ValueError("Canonical binding")
 if plan["environment_lock"]!={"bytes":len(sf["ENVIRONMENT_LOCK.json"].encode()),"sha256":digest(sf["ENVIRONMENT_LOCK.json"].encode())}:raise ValueError("Environment lock")
 for field in ("expected_setup","expected_calls","expected_totals","expected_actor_modes"):
  if plan[field]!=protocol[field]:raise ValueError("Counts/setup plan "+field)
 if plan["expected_requests"]!=protocol["qualification"]["online_requests"]or plan["control_group_names"]!=protocol["qualification"]["controls"]["groups"]:raise ValueError("Fixed matrix")
 if plan["result_schema"]!=protocol["profile"]+".qualification"or ef["nop_success.py"]!=sf["nop_success.py"]:raise ValueError("Result gate")
 numerical=protocol["numerical_imports"]
 if len(numerical)!=len(set(numerical))or not set(numerical)<=declared:raise ValueError("Numerical closure")
 for path,variable,allowed in (("source/run_online_qualification.py","modules",numerical),("source/execution/supervise.py","plan",plan),("source/execution/nop_success.py","plan",plan)):
  for node in ast.walk(trees[path]):
   if isinstance(node,ast.Subscript)and isinstance(node.value,ast.Name)and node.value.id==variable and isinstance(node.slice,ast.Constant)and isinstance(node.slice.value,str)and node.slice.value not in allowed:raise ValueError("Missing actual gate field "+node.slice.value)
 if Path(plan["owned_work_root"])!=root or request["cwd"]!=str(root)or request["idempotency_key"]!=plan["operator_key"]:raise ValueError("Unique root/key")
 argv=request["args"]
 if argv[:4]!=["-I","-S","-B",str(execution/"supervise.py")]or len(argv)!=12 or "--bank-root"in argv:raise ValueError("Supervisor-only argv")
 for name,value in {"--output":str(root/plan["output_name"]),"--publication":str(root/"ROOT_ACTUAL_PUBLICATION.json"),"--commit":"ROOT_ACTUAL_COMMIT_REQUIRED","--executor-manifest":"ROOT_ACTUAL_EXECUTOR_MANIFEST_REQUIRED"}.items():
  if argv.count(name)!=1 or argv[argv.index(name)+1]!=value:raise ValueError("Request argument "+name)
 for key,pkey in (("timeout_seconds","normal_operator_seconds"),("cpu_quota_percent","cpu_percent"),("memory_max_bytes","memory_bytes"),("nice","nice")):
  if request[key]!=plan["resources"][pkey]:raise ValueError("Operator resource "+key)
 if request["executable"]!=plan["python"]or plan["automatic_retry"]is not False or request["env"]!={"PYTHONDONTWRITEBYTECODE":"1",**{k:"1"for k in plan["thread_variables"]}}:raise ValueError("Executable/no retry/threads")
 entry=next(n for n in trees["source/nop_online.py"].body if isinstance(n,ast.FunctionDef)and n.name=="infer")
 positional=[n.arg for n in entry.args.args];keyword=[n.arg for n in entry.args.kwonlyargs]
 if positional!=["owner","embedding","packet","kernel","uniforms"]or keyword!=["static","meter"]:raise ValueError("Prefix signature")
 for node in ast.walk(entry):
  if isinstance(node,ast.Call)and isinstance(node.func,ast.Attribute)and isinstance(node.func.value,ast.Name)and (node.func.value.id,node.func.attr)in (("core","forward"),("core","emit"),("core","emit_all"),("core","Tree")):raise ValueError("Tree/cache call in infer")
 inherited=json.loads(sf["DEPENDENCIES.json"])["inherited"]
 prior=Path("/home/qian-qi/work/ndu-natural400-direct-head-pilot-29c21622-20261226-v2r2/source")
 for name,wanted in inherited.items():
  b=(prior/name).read_bytes()
  if b!=(source/name).read_bytes()or {"bytes":len(b),"sha256":digest(b)}!=wanted:raise ValueError("Inherited source changed "+name)
 if len(inherited)!=26:raise ValueError("Fixed inherited closure")
 save(root/"INHERITED_BYTES.json",{"commit":"bc10ecf14031e4d0fd2524f1abcdef58061f2f58","files":inherited,"all_exact":True,"new_scientific_calls":0})
 save(root/"ADMISSION_CONTRACT_STATIC_REVIEW.json",{"passed":True,"schema_literal":literals,"source_plan_request_exact":True,"N":1,"index":8,"infer_positional":positional,"infer_keywords":keyword,"no_Tree_or_cache_call":True,"fixed_comparisons":22,"pure_control_groups":6,"fixed_call_rows":len(plan["expected_calls"]),"new_scientific_calls":0})
 job=os.environ.get("HEPTA_RUNTIME_JOB_ID")
 result={"status":"PASSED","source_manifest":packet["source_manifest"]["sha256"],"executor_manifest":packet["executor_manifest"]["sha256"],"source_packet":{"bytes":len(raw),"sha256":digest(raw)},"files":allhashes,"python_ast_compile":rows,"source_payload_count":len(sf),"executor_payload_count":len(ef),"actual_python":{"path":str(Path(sys.executable).resolve()),"version":sys.version,"sha256":digest(Path(sys.executable).read_bytes())},"runtime_job_id":job,"wall_seconds":time.monotonic()-start,"new_source_imports":0,"new_numeric_or_bank_or_codec_calls":0,"new_scientific_processes":0}
 save(root/"STATIC_PREPARATION.json",result)
 archive=root/"Source_Only_Natural400_Online_Prefix_v1.zip"
 with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_STORED)as z:
  for path in sorted(root.rglob("*")):
   if path.is_file()and path!=archive:z.write(path,str(path.relative_to(root)))
 with zipfile.ZipFile(archive)as z:
  if z.testzip()is not None:raise ValueError("Source archive CRC")
 receipt={"passed":True,"source":packet["source_manifest"]["sha256"],"executor":packet["executor_manifest"]["sha256"],"source_files":len(sf),"executor_files":len(ef),"python_ast_compile":len(rows),"archive":{"bytes":archive.stat().st_size,"sha256":digest(archive.read_bytes())},"runtime_job_id":job,"wall_seconds":time.monotonic()-start,"new_scientific_calls":0}
 save(root/"STATIC_RECEIPT.json",receipt);print(json.dumps(receipt,sort_keys=True))
except BaseException as error:
 failure={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc(),"new_scientific_calls":0}
 try:save(root/"STATIC_FAILURE.json",failure)
 except BaseException:pass
 raise
