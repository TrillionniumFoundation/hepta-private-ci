"""Normal public Colab, one synthetic compiler study, no checkpoint input."""
from __future__ import annotations
import time
START=time.monotonic()
import base64,hashlib,importlib.metadata,importlib.util,json,os,resource,signal,stat,sys,traceback,types,zipfile,zlib
from pathlib import Path
KEY="wsp-compiler-semantics-bd719729-v1"
ROOT=Path.cwd()/("work_"+KEY)
WALL=120.;CPU=60.;MAX_FILE=8*1024**2;MAX_WORK=64*1024**2
IO={"files":0,"bytes":0}
AUDIT={"network_or_child_attempts":0,"SDK_import_attempts":0}
def need(ok,code):
 if not ok:raise RuntimeError(code)
def sha(b):return hashlib.sha256(b).hexdigest()
def wire(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def cpu():
 r=resource.getrusage(resource.RUSAGE_SELF);return r.ru_utime+r.ru_stime
def due(reserve=0.):
 need(time.monotonic()-START<WALL-reserve,"WALL_LIMIT");need(cpu()<CPU-reserve,"CPU_LIMIT")
def stop(signum,frame):raise TimeoutError("CPU_LIMIT" if signum==signal.SIGXCPU else "WALL_LIMIT")
def create(path,raw):
 need(type(raw) is bytes and len(raw)<=MAX_FILE,"OUTPUT_FILE_CAP")
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,"wb") as f:
  need(f.write(raw)==len(raw),"COMPLETE_WRITE");f.flush();os.fsync(f.fileno())
 return {"path":str(path),"bytes":len(raw),"sha256":sha(raw)}
def hash_regular(path):
 due();nominal=str(path);p=Path(path).resolve(strict=True)
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  a=os.fstat(fd);need(stat.S_ISREG(a.st_mode) and a.st_size<=1024**3,"REGULAR_RUNTIME")
  h=hashlib.sha256();n=0
  while True:
   due();b=os.read(fd,1024**2)
   if not b:break
   n+=len(b);IO["bytes"]+=len(b);need(n<=1024**3 and IO["bytes"]<=2*1024**3,"RUNTIME_READ_CAP");h.update(b)
  z=os.fstat(fd)
  need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns) and n==a.st_size,"STABLE_RUNTIME")
 finally:os.close(fd)
 IO["files"]+=1
 return {"nominal_path":nominal,"path":str(p),"bytes":n,"sha256":h.hexdigest()}
def audit(event,args):
 if event in ("socket.connect","socket.connect_ex","subprocess.Popen","os.system","os.fork","os.posix_spawn","os.exec","os.spawn"):
  AUDIT["network_or_child_attempts"]+=1;raise PermissionError("NO_NETWORK_OR_CHILD")
 if event=="import" and args and str(args[0]).startswith(("hepta","hia_agent")):
  AUDIT["SDK_import_attempts"]+=1;raise PermissionError("NO_HEPTA_SDK")
def unpack(encoded,cap):
 packed=base64.b64decode(encoded,validate=True);z=zlib.decompressobj();raw=z.decompress(packed,cap+1)
 need(len(raw)<=cap and z.eof and not z.unused_data and not z.unconsumed_tail,"BOUNDED_SOURCE_PACKAGE")
 return json.loads(raw)
def inventory():
 rows=[]
 for p in sorted(ROOT.rglob("*")):
  s=p.lstat();need(not stat.S_ISLNK(s.st_mode),"NO_WORK_SYMLINK")
  if stat.S_ISDIR(s.st_mode):continue
  need(stat.S_ISREG(s.st_mode) and s.st_size<=MAX_FILE,"WORK_FILE_CAP")
  b=p.read_bytes();rows.append({"path":p.relative_to(ROOT).as_posix(),"bytes":len(b),"sha256":sha(b)})
 need(len(rows)<=128 and sum(r["bytes"] for r in rows)<=MAX_WORK,"TOTAL_WORK_CAP")
 return rows
def module(name,path):
 need(name not in sys.modules,"NEW_MODULE")
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec)
 sys.modules[name]=m;spec.loader.exec_module(m);return m
def package(name,path):
 need(name not in sys.modules,"NEW_PACKAGE")
 m=types.ModuleType(name);m.__path__=[str(path)];m.__package__=name;sys.modules[name]=m
 module(name+"._validation",path/"_validation.py")
 return module(name+".mlp_backend",path/"mlp_backend.py"),module(name+".python_mlp",path/"python_mlp.py")
def runtime(requirements):
 need(sys.version==requirements["python"] and sys.byteorder=="little" and os.uname().machine=="x86_64","FROZEN_PYTHON")
 versions={n:importlib.metadata.version(n) for n in ("torch","numpy")}
 need(versions==requirements["versions"],"FROZEN_PACKAGE_VERSIONS")
 fixed=[]
 for d in requirements["fixed_metadata_and_executable"]:
  a=hash_regular(d["path"]);need(a["bytes"]==d["bytes"] and a["sha256"]==d["sha256"],"FROZEN_METADATA_BYTES");fixed.append(a)
 selected=[]
 for name in ("torch","numpy"):
  dist=importlib.metadata.distribution(name)
  for rel in dist.files or ():
   r=str(rel)
   chosen=(r in ("torch/__init__.py","torch/nn/modules/linear.py","torch/nn/modules/module.py","torch/nn/init.py","torch/lib/libc10.so","torch/lib/libtorch_cpu.so","torch/lib/libtorch_python.so","numpy/__init__.py")
     or (r.startswith("torch/_C.") and r.endswith(".so")) or (r.startswith("numpy/_core/_multiarray_umath.") and r.endswith(".so"))
     or ("numpy.libs/" in r and r.endswith(".so")))
   if chosen:selected.append(hash_regular(dist.locate_file(rel)))
 need(8<=len(selected)<=24,"SELECTED_RUNTIME_KEYS")
 return {"schema":"hepta.wsp-compiler.actual-runtime.v1","python":sys.version,"executable":sys.executable,
   "versions":versions,"fixed":fixed,"selected":selected,"selected_keys_not_full_dynamic_loader_closure":True,
   "affinity":sorted(os.sched_getaffinity(0)),"runtime_hash_io_prefix":dict(IO)}
def execute(source,auth):
 due();ROOT.mkdir(mode=0o700,exist_ok=False);files=source["files"]
 need(source["schema"]=="hepta.wsp-compiler.source-package.v1" and type(files) is list and len(files)<=40,"SOURCE_PACKAGE")
 seen=set();total=0
 for d in files:
  p=Path(d["path"]);need(not p.is_absolute() and ".." not in p.parts and d["path"] not in seen,"RELATIVE_UNIQUE_SOURCE")
  seen.add(d["path"]);raw=d["content"].encode();need(len(raw)==d["bytes"] and sha(raw)==d["sha256"],"SOURCE_BYTES")
  total+=len(raw);need(total<=512*1024,"SOURCE_TOTAL");create(ROOT/p,raw)
 frozen_raw=(ROOT/"SOURCE_FREEZE.json").read_bytes();frozen=json.loads(frozen_raw)
 review_raw=auth["source_review"].encode();admission_raw=auth["root_admission"].encode()
 review=json.loads(review_raw);admission=json.loads(admission_raw)
 need(review["review_pass"] is True and review["source_freeze_sha256"]==sha(frozen_raw)
   and admission["execution_id"]==KEY and admission["scientific_execution_admitted"] is True
   and admission["source_freeze_sha256"]==sha(frozen_raw) and admission["source_review_sha256"]==sha(review_raw)
   and admission["production_adoption_admitted"] is False,"ROOT_ADMISSION")
 create(ROOT/"SOURCE_REVIEW.json",review_raw);create(ROOT/"ROOT_ADMISSION.json",admission_raw)
 need(frozen["execution_id"]==KEY and frozen["schema"]=="hepta.wsp-compiler.source-freeze.v1","FREEZE_IDENTITY")
 def check_sources():
  for d in frozen["files"]:
   b=(ROOT/d["path"]).read_bytes();need(len(b)==d["bytes"] and sha(b)==d["sha256"],"FROZEN_SOURCE_CLOSURE")
 check_sources()
 create(ROOT/"INTENT.json",wire({"execution_id":KEY,"source_freeze_sha256":sha(frozen_raw),
  "admission_sha256":sha(admission_raw),"scientific_rerun":False,"scope":"synthetic finite public component","native_HIA_calls":0}))
 req=json.loads((ROOT/"ENVIRONMENT_REQUIREMENTS.json").read_bytes());env=runtime(req);create(ROOT/"RUNTIME_BEFORE.json",wire(env))
 import torch,numpy
 torch.set_num_threads(1);torch.set_num_interop_threads(1)
 need(torch.__version__==req["versions"]["torch"] and numpy.__version__==req["versions"]["numpy"],"IMPORTED_VERSIONS")
 ob,op=package("wsp_original",ROOT/"original_source/wsp_compiler")
 sb,sp=package("wsp_strict",ROOT/"strict_source")
 contract=module("wsp_strict_contract",ROOT/"strict_source/strict_contract.py")
 study=module("wsp_finite_study",ROOT/"source/study_cases.py")
 record=ROOT/"RECORDS.jsonl";fd=os.open(record,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 h=hashlib.sha256();size=0;rows=0
 def emit(x):
  nonlocal size,rows
  due();raw=wire(x);need(len(raw)<=128*1024 and size+len(raw)<=MAX_FILE,"RECORD_CAP")
  pos=0
  while pos<len(raw):
   n=os.write(fd,raw[pos:]);need(n>0,"RECORD_WRITE");pos+=n
  size+=len(raw);rows+=1;h.update(raw);os.fsync(fd)
 try:
  result=study.run({"backend_original":ob,"python_original":op,"backend_strict":sb,"python_strict":sp,"strict_contract":contract},emit,due)
 finally:
  os.fsync(fd);os.close(fd)
  create(ROOT/"OBSERVED_COUNTS_PREFIX.json",wire({"counts":study.COUNTS,"completed_records":rows,
   "record_bytes":size,"record_sha256":h.hexdigest(),"prefix_may_be_from_failed_execution":True}))
 need(rows==90,"ALL_DECLARED_RECORDS");b=record.read_bytes();need(len(b)==size and sha(b)==h.hexdigest(),"RECORD_READBACK")
 after=[]
 for d in env["fixed"]+env["selected"]:
  a=hash_regular(d["path"]);need(a["bytes"]==d["bytes"] and a["sha256"]==d["sha256"],"RUNTIME_KEYS_UNCHANGED");after.append(a)
 check_sources();need(AUDIT=={"network_or_child_attempts":0,"SDK_import_attempts":0},"EFFECT_BOUNDARY")
 rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024;need(rss<=2*1024**3,"RSS_SUCCESS_CAP")
 result.update(source_freeze_sha256=sha(frozen_raw),records={"path":"RECORDS.jsonl","bytes":size,"sha256":h.hexdigest(),"rows":rows},
  runtime_keys_equal_after=True,source_bytes_equal_after=True,audit=dict(AUDIT),runtime_hash_io=dict(IO),
  runtime_versions=env["versions"],resource_measurements={"process_cpu_prefix_s":cpu(),"wall_prefix_s":time.monotonic()-START,
   "peak_rss_bytes":rss,"prefix_ends_before_final_archive_fsync":True,"actual_affinity":sorted(os.sched_getaffinity(0))})
 create(ROOT/"RUNTIME_AFTER.json",wire({"files":after,"all_match":True}));create(ROOT/"RESULT.json",wire(result));return result
def submission_main(source_encoded,auth_encoded):
 signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
 signal.setitimer(signal.ITIMER_REAL,max(.001,WALL-(time.monotonic()-START)))
 signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
 resource.setrlimit(resource.RLIMIT_CPU,(60,61));resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,8*1024**3))
 resource.setrlimit(resource.RLIMIT_FSIZE,(MAX_FILE,MAX_FILE));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 sys.dont_write_bytecode=True
 for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):os.environ[name]="1"
 affinity=sorted(os.sched_getaffinity(0));need(bool(affinity),"AVAILABLE_CPU");os.sched_setaffinity(0,{affinity[0]})
 sys.addaudithook(audit);code=1;result=None;failure=None
 try:
  result=execute(unpack(source_encoded,1024**2),unpack(auth_encoded,65536));due(reserve=5.);code=0
 except BaseException as exc:
  failure={"type":type(exc).__name__,"message":str(exc)[:3000],"traceback":traceback.format_exc()[-6000:]}
  if ROOT.is_dir():
   try:create(ROOT/"FAILURE.json",wire({"execution_id":KEY,"failure":failure,"automatic_retry":False,"completed_prefix_only":True,"audit":dict(AUDIT)}))
   except BaseException:pass
 try:
  due(reserve=1.)
  if ROOT.is_dir():
   files=inventory()
   create(ROOT/"ARTIFACT_MANIFEST.json",wire({"execution_id":KEY,"files_excluding_this_manifest":files,
    "component_exit_proposed":code,"failure":failure,"external_process_exit_and_provider_state_required":True}))
   files=inventory();archive=Path.cwd()/"WSP_COMPILER_SEMANTICS_COMPLETE.zip"
   with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for row in files:due();z.write(ROOT/row["path"],row["path"])
   fd=os.open(archive,os.O_RDONLY|os.O_NOFOLLOW)
   try:os.fsync(fd)
   finally:os.close(fd)
   need(archive.stat().st_size<=MAX_FILE,"ARTIFACT_CAP");b=archive.read_bytes()
   summary={"schema":"hepta.wsp-compiler.cloud-summary.v1","execution_id":KEY,"component_exit_proposed":code,
    "component_completed":code==0,"failure":failure,"counts":None if result is None else result["counts"],
    "archive":{"name":archive.name,"bytes":len(b),"sha256":sha(b)},
    "source_freeze_sha256":None if result is None else result["source_freeze_sha256"],
    "wall_before_summary_fsync_s":time.monotonic()-START,"cpu_before_summary_fsync_s":cpu(),"audit":dict(AUDIT),
    "whole_process_exit_and_normal_provider_terminal_still_required":True}
   create(Path.cwd()/"WSP_COMPILER_SUMMARY.json",wire(summary))
   fd=os.open(Path.cwd(),os.O_RDONLY|os.O_DIRECTORY)
   try:os.fsync(fd)
   finally:os.close(fd)
  due()
 except BaseException as exc:
  code=1;print(json.dumps({"finalization_error":type(exc).__name__,"message":str(exc)[:2000]}),flush=True)
 print(json.dumps({"execution_id":KEY,"exit_code":code,"wall_after_final_fsync_s":time.monotonic()-START,"whole_process_exit_still_required":True},sort_keys=True),flush=True)
 return code
