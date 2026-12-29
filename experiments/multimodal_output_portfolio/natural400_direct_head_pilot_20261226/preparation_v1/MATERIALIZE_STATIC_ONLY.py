import ast,hashlib,json,os,sys,time,traceback,zipfile
from pathlib import Path
start=time.monotonic()
root=Path("/home/qian-qi/work/ndu-natural400-direct-head-pilot-29c21622-20261226-v1")
raw=sys.stdin.buffer.read(1<<20)
expected="82b66cbf9467484dfab92ccf516318bcc42f3bd984fd636e33b810857d9991ce"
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
 plan=json.loads(executor_files["PLAN_FIXED.json"])
 if plan["source_manifest"]!=packet["science_manifest_sha256"]:raise ValueError("Actual plan binding")
 if executor_files["nhp_success.py"]!=source_files["nhp_success.py"]:raise ValueError("Outer success gate bytes")
 binding=json.loads(source_files["FROZEN_C_BINDING_original.json"])
 canonical=digest(json.dumps(binding,sort_keys=True,separators=(",",":")).encode())
 if canonical!=plan["binding_canonical_sha256"]:raise ValueError("Canonical C binding")
 job=os.environ.get("HEPTA_RUNTIME_JOB_ID")
 result={"status":"PASSED","source_manifest":packet["science_manifest_sha256"],"executor_manifest":packet["executor_manifest_sha256"],"source_packet":{"bytes":len(raw),"sha256":digest(raw)},"files":allhashes,"python_ast_compile":ast_rows,"source_payload_count":len(source_files),"executor_payload_count":len(executor_files),"actual_python":{"path":str(Path(sys.executable).resolve()),"version":sys.version,"sha256":digest(Path(sys.executable).read_bytes())},"runtime_job_id":job,"wall_seconds":time.monotonic()-start,"new_source_imports":0,"new_numeric_or_bank_or_codec_calls":0,"new_scientific_processes":0}
 save(root/"STATIC_PREPARATION.json",result)
 archive=root/"Source_Only_Natural400_Direct_Head_Pilot_v1.zip"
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
