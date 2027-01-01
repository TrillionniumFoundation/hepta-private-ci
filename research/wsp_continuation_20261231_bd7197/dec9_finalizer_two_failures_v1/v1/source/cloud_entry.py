"""Frozen Colab entry; an exact source package and Root authorization are appended.
This module contains definitions only. It does not authorize its own execution.
"""
from __future__ import annotations
import base64,gzip,hashlib,importlib.util,io,json,os,resource,signal,stat,sys,time,urllib.request,zipfile,zlib
from pathlib import Path
TASK_NAME="wsp_dec9_current_source_colab_bd719729_v1"
KEY="wsp-bd719729-dec9-current-source-colab-once-v1"
START=None;BOOTSTRAP_DEADLINE=None;SUCCESS=None;HARD=None
TASK=None;C=None;NETWORK_OPEN=False;SCIENCE_OPEN=False;CHILD_ATTEMPTS=0;OWNER=None
TRANSPORT={"attempts":0,"completed":0,"compressed_bytes_completed":0,"uncompressed_bytes_completed":0}
def need(ok,message):
 if not ok:raise RuntimeError(message)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def wire(value):return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def stop(signum,frame):raise TimeoutError("Colab complete-task wall/CPU deadline")
def timeout_until(deadline):
 need(time.monotonic()<deadline,"absolute deadline exhausted")
 signal.setitimer(signal.ITIMER_REAL,max(.001,deadline-time.monotonic()))
def write_new(p,raw):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  with os.fdopen(fd,"wb",closefd=False) as f:f.write(raw);f.flush();os.fsync(f.fileno())
 finally:os.close(fd)
 d=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(d)
 finally:os.close(d)
 return {"path":str(p),"bytes":len(raw),"sha256":sha(raw)}
def descriptor(p):
 p=Path(p);s=p.lstat();need(stat.S_ISREG(s.st_mode),"regular file")
 h=hashlib.sha256()
 with p.open("rb") as f:
  for b in iter(lambda:f.read(1048576),b""):h.update(b)
 return {"path":str(p),"bytes":s.st_size,"sha256":h.hexdigest()}
def unpack(value,max_bytes):
 need(type(value) is str and len(value)<=262144,"encoded source extent")
 compressed=base64.b64decode(value,validate=True)
 z=zlib.decompressobj();raw=z.decompress(compressed,max_bytes+1)
 need(len(raw)<=max_bytes and z.eof and not z.unused_data and not z.unconsumed_tail,"bounded compressed package")
 return json.loads(raw)
def parent_guard(event,args):
 global CHILD_ATTEMPTS
 if event=="import" and args and str(args[0]).split(".")[0] in ("torch","numpy","scipy","torchvision"):
  raise PermissionError("parent cannot import numerical packages")
 if event=="socket.connect" and not NETWORK_OPEN:raise PermissionError("network only in fixed public transport phase")
 if event in ("os.system","os.posix_spawn"):raise PermissionError("unexpected external work")
 if event=="subprocess.Popen":
  need(SCIENCE_OPEN and CHILD_ATTEMPTS==0,"one scientific child and no other subprocess")
  argv=args[1];need(type(argv) is list and argv[:4]==[
   "/usr/bin/python3","-I","-B",str(TASK/"source/run_worker.py")],"fixed child")
  CHILD_ATTEMPTS+=1
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):raise RuntimeError("redirect is outside fixed source transport")
def transport(pins):
 global NETWORK_OPEN
 out=TASK/"transport_once";out.mkdir(mode=0o700,exist_ok=False)
 event_path=out/"EVENTS.jsonl";events=event_path.open("xb");os.fchmod(events.fileno(),0o600)
 opener=urllib.request.build_opener(NoRedirect())
 done=[];NETWORK_OPEN=True
 try:
  for index,item in enumerate(pins["transport"]):
   need(time.monotonic()<BOOTSTRAP_DEADLINE,"transport deadline")
   need(item["url"].startswith(("https://raw.githubusercontent.com/FabSchmeiss/FromDiagnosisToRepair/76a4b00513e4d1abb55794efd6617ce3dbd22168/",
                               "https://ossci-datasets.s3.amazonaws.com/mnist/")),"fixed public URL")
   TRANSPORT["attempts"]+=1
   events.write(wire({"event":"intent","index":index,"url":item["url"]}));events.flush();os.fsync(events.fileno())
   request=urllib.request.Request(item["url"],headers={"User-Agent":"Hepta-Scoped-Public-Research/1"})
   with opener.open(request,timeout=min(15,max(.001,BOOTSTRAP_DEADLINE-time.monotonic()))) as response:
    need(response.status==200 and response.geturl()==item["url"],"fixed HTTPS 200 response")
    chunks=[];size=0
    while True:
     need(time.monotonic()<BOOTSTRAP_DEADLINE,"transport chunk deadline")
     b=response.read(1048576)
     if not b:break
     size+=len(b);need(size<=item["max_transport_bytes"],"transport byte bound");chunks.append(b)
   raw=b"".join(chunks)
   TRANSPORT["compressed_bytes_completed"]+=len(raw)
   need(TRANSPORT["compressed_bytes_completed"]<=20000000,"complete transport cap")
   relative=Path(item["output"]["path"])
   need(not relative.is_absolute() and ".." not in relative.parts,"fixed destination")
   target=TASK/relative;target.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
   raw_sha=sha(raw)
   if item["kind"]=="raw":
    value=raw
   else:
    need(item["kind"]=="gzip","transport kind")
    # Byte-only decompression, never IDX/tensor interpretation.
    pieces=[];total=0
    with gzip.GzipFile(fileobj=io.BytesIO(raw),mode="rb") as z:
     while True:
      need(time.monotonic()<BOOTSTRAP_DEADLINE,"gzip deadline")
      b=z.read(1048576)
      if not b:break
      total+=len(b);need(total<=item["output"]["bytes"],"bounded decompressed raw file");pieces.append(b)
    value=b"".join(pieces)
   need(len(value)==item["output"]["bytes"] and sha(value)==item["output"]["sha256"],"precommitted public bytes")
   d=write_new(target,value);TRANSPORT["completed"]+=1
   TRANSPORT["uncompressed_bytes_completed"]+=len(value)
   receipt={"index":index,"url":item["url"],"compressed_bytes":len(raw),"compressed_sha256":raw_sha,
            "output":d,"kind":item["kind"],"attempts":1}
   done.append(receipt);events.write(wire({"event":"return",**receipt}));events.flush();os.fsync(events.fileno())
  need(TRANSPORT["attempts"]==TRANSPORT["completed"]==33,"33 one-shot transports")
 finally:
  NETWORK_OPEN=False;events.flush();os.fsync(events.fileno());events.close()
 return write_new(out/"RESULT.json",wire({"schema":"hepta.diagnosis-repair.public-transport.v1",
   "execution_id":KEY,"completed":done,"counts":TRANSPORT,"automatic_retry":False,
   "test_raw_hashing_is_not_semantic_decode":True,"elapsed_prefix_from_task_start_s":time.monotonic()-START}))

TASK_INVENTORY_ENTRY_LIMIT=8192
TASK_INVENTORY_DEPTH_LIMIT=32
def _inventory_signature(s):
 return (s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def all_task_files():
 """Bounded lstat-only inventory; content hashes are not implied by this result."""
 root=Path(TASK);rs=root.lstat()
 need(stat.S_ISDIR(rs.st_mode) and not stat.S_ISLNK(rs.st_mode),"regular task directory")
 pending=[(root,0,_inventory_signature(rs))];rows=[];entries=total=0
 while pending:
  directory,depth,expected=pending.pop()
  need(_inventory_signature(directory.lstat())==expected,"task directory identity changed")
  with os.scandir(directory) as children:
   for child in children:
    entries+=1;need(entries<=TASK_INVENTORY_ENTRY_LIMIT,"bounded task inventory entries")
    p=Path(child.path);s=p.lstat()
    need(not stat.S_ISLNK(s.st_mode),"no task symlink")
    if stat.S_ISDIR(s.st_mode):
     need(depth+1<=TASK_INVENTORY_DEPTH_LIMIT,"bounded task inventory depth")
     pending.append((p,depth+1,_inventory_signature(s)))
    else:
     need(stat.S_ISREG(s.st_mode),"regular task inventory file")
     total+=s.st_size;need(total<=1073741824,"task total working-byte success cap")
     rows.append({"path":str(p),"bytes":s.st_size,"identity":_inventory_signature(s)})
  need(_inventory_signature(directory.lstat())==expected,"task directory changed during inventory")
 return sorted(rows,key=lambda d:d["path"])
class LimitedFile:
 def __init__(self,file,limit):self.file=file;self.limit=limit
 def write(self,b):
  need(self.file.tell()+len(b)<=self.limit,"provider artifact cap")
  return self.file.write(b)
 def __getattr__(self,name):return getattr(self.file,name)
def export_artifact(code,error,phase_details):
 """Preserve full successful science ZIP or all failed scientific prefixes."""
 out=Path.cwd()/"DEC9_CURRENT_SOURCE_COMPLETE.zip"
 members={}
 science_zip=TASK/"execution_once/DIAGNOSIS_CURRENT_SOURCE_EVIDENCE.private.zip"
 for item in all_task_files():
  p=Path(item["path"]);rel=p.relative_to(TASK).as_posix()
  if rel.startswith(("raw/","official/")):continue
  if rel.startswith("execution_once/") and science_zip.is_file():
   if p not in (science_zip,TASK/"execution_once/OWNER_TERMINAL.json"):continue
  need(_inventory_signature(p.lstat())==item["identity"],"export member changed after inventory")
  d=descriptor(p)
  need(d["bytes"]==item["bytes"] and _inventory_signature(p.lstat())==item["identity"],
       "export member changed during content hashing")
  members[rel]=d
 # Successful inner archive contains every fixed raw MNIST and official file.
 # On failure the hashes and transport transcript remain, not invented completion.
 manifest={"schema":"hepta.diagnosis-repair.cloud-export-manifest.v1","execution_id":KEY,
  "status_before_export":"completed" if code==0 else "failed","error":error,
  "members":[dict(member=k,**d) for k,d in sorted(members.items())],
  "transport":TRANSPORT,"one_scientific_child_attempts":CHILD_ATTEMPTS,
  "phase_details":phase_details,"complete_inputs_in_inner_zip":science_zip.is_file() and code==0,
  "source_runtime_identical_to_old_ROG":False,"production_adoption_count":0}
 mraw=wire(manifest)
 with out.open("xb") as rawfile:
  os.fchmod(rawfile.fileno(),0o600)
  bounded=LimitedFile(rawfile,32505856)
  with zipfile.ZipFile(bounded,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
   for member,d in sorted(members.items()):
    need(time.monotonic()<SUCCESS,"export deadline")
    raw=Path(d["path"]).read_bytes()
    need(len(raw)==d["bytes"] and sha(raw)==d["sha256"],"export input identity")
    z.writestr(member,raw,compress_type=zipfile.ZIP_STORED if member.endswith(".zip") else zipfile.ZIP_DEFLATED)
   z.writestr("CLOUD_EXPORT_MANIFEST.json",mraw)
  rawfile.flush();os.fsync(rawfile.fileno())
 d=os.open(Path.cwd(),os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(d)
 finally:os.close(d)
 archive=descriptor(out);need(archive["bytes"]<=32505856,"ZIP cap with one MiB summary reserve")
 with zipfile.ZipFile(out) as z:
  need(sorted(z.namelist())==sorted([*members,"CLOUD_EXPORT_MANIFEST.json"]),"export namespace")
  for member,d in members.items():
   need(time.monotonic()<SUCCESS,"export readback deadline")
   raw=z.read(member);need(len(raw)==d["bytes"] and sha(raw)==d["sha256"],"export complete readback")
  need(z.read("CLOUD_EXPORT_MANIFEST.json")==mraw,"export manifest readback")
 return archive

def execute_package(package,authorization):
 global TASK,C,SCIENCE_OPEN,OWNER
 need(package["schema"]=="hepta.diagnosis-repair.cloud-source-package.v1","source package schema")
 files=package["files"]
 need(type(files) is list and len(files)<=32,"bounded source package")
 by={f["path"]:f for f in files};need(len(by)==len(files),"unique source paths")
 for f in files:
  p=Path(f["path"]);need(not p.is_absolute() and ".." not in p.parts and p.as_posix()==f["path"],"source path")
  raw=f["content"].encode();need(len(raw)==f["bytes"] and sha(raw)==f["sha256"],"source payload identity")
 sf=json.loads(by["SOURCE_FREEZE.json"]["content"])
 need(sf["schema"]=="hepta.diagnosis-repair.source-freeze.v1","source freeze")
 need(set(by)=={d["path"] for d in sf["files"]}|{"SOURCE_FREEZE.json"},"complete frozen package")
 for d in sf["files"]:
  f=by[d["path"]];need(f["bytes"]==d["bytes"] and f["sha256"]==d["sha256"],"freeze member")
 need(authorization["schema"]=="hepta.diagnosis-repair.cloud-authorization-package.v1","authorization container")
 auth={}
 for role,name in (("independent_review","FINAL_EXECUTION_REVIEW.json"),("root_admission","ROOT_ADMISSION.json")):
  f=authorization[role];raw=f["content"].encode()
  need(f["path"]==name and len(raw)==f["bytes"] and sha(raw)==f["sha256"],"original authorization bytes")
  auth[role]=json.loads(raw)
 review,admission=auth["independent_review"],auth["root_admission"]
 sfsha=by["SOURCE_FREEZE.json"]["sha256"]
 need(review["review_pass"] is True and review["scientific_execution_admitted"] is True
      and review["source_freeze_sha256"]==sfsha,"independent cloud source admission before materialization")
 need(admission["scientific_execution_admitted"] is True and admission["execution_id"]==KEY
      and admission["source_freeze_sha256"]==sfsha
      and admission["independent_review_sha256"]==authorization["independent_review"]["sha256"],
      "Root admission before scientific preparation")
 need(sys.version=="3.13.18 (main, Oct 26 2026, 15:28:15) [GCC 13.3.0]"
      and sys.executable=="/usr/bin/python3" and sorted(os.sched_getaffinity(0))==[0,1],"actual cloud identity unchanged")
 need(not any(m in sys.modules for m in ("numpy","torch","scipy","torchvision")),"fresh parent")
 new_task=Path.cwd()/TASK_NAME;new_task.mkdir(mode=0o700,exist_ok=False)
 TASK=new_task
 for f in files:write_new(TASK/f["path"],f["content"].encode())
 for role in ("independent_review","root_admission"):
  f=authorization[role];write_new(TASK/f["path"],f["content"].encode())
 sys.path.insert(0,str(TASK/"source"))
 import once_common as common
 C=common
 C.review_and_admission(review,admission,sfsha,by["FIXED_INPUTS.json"]["sha256"],
  by["CLOUD_METADATA.json"]["sha256"],authorization["independent_review"]["sha256"])
 sys.addaudithook(parent_guard)
 pins=json.loads(by["FIXED_INPUTS.json"]["content"])
 transport_receipt=transport(pins)
 timeout_until(BOOTSTRAP_DEADLINE)
 import prepare_once
 review_desc=C.descriptor(TASK/"FINAL_EXECUTION_REVIEW.json")
 inf_desc,preflight_desc=prepare_once.prepare(sfsha,review_desc,BOOTSTRAP_DEADLINE)
 need(time.monotonic()<BOOTSTRAP_DEADLINE,"all fixed inputs and runtime preflight before 90 seconds")
 cfg={"schema":"hepta.diagnosis-repair.colab-run-config.v1","execution_id":KEY,"science_key":KEY,
  "resources":C.RESOURCE,"python":C.EXPECTED_PYTHON,"source_freeze":C.descriptor(TASK/"SOURCE_FREEZE.json"),
  "input_freeze":inf_desc,"final_review":review_desc,"fixed_inputs":C.descriptor(TASK/"FIXED_INPUTS.json"),
  "cloud_metadata":C.descriptor(TASK/"CLOUD_METADATA.json")}
 cfg_d=C.write_json(TASK/"RUN_CONFIG.json",cfg);ad_d=C.descriptor(TASK/"ROOT_ADMISSION.json")
 C.write_json(TASK/"SCIENTIFIC_GATE.json",{"schema":"hepta.diagnosis-repair.cloud-actual-gate.v1",
  "execution_id":KEY,"config":cfg_d,"admission":ad_d,"preflight":preflight_desc,
  "model_calls_before_gate":0,"ready_for_the_one_child":True,"parent_numeric_imports":0})
 SCIENCE_OPEN=True
 import run_supervisor as owner
 OWNER=owner
 # This import installs the reviewed 480/484-second supervisor controls in
 # this same parent; it creates no extra supervisor subprocess.
 rc=owner.main(["--config",cfg_d["path"],"--config-sha",cfg_d["sha256"],
  "--admission",ad_d["path"],"--admission-sha",ad_d["sha256"]])
 SCIENCE_OPEN=False
 need(rc==0,"scientific supervisor returned failure")
 need(CHILD_ATTEMPTS==1 and owner.CLEANUP.get("reaped") is True,"one child returned and reaped")
 return {"transport":transport_receipt,"preflight":preflight_desc,"config":cfg_d,
         "owner_terminal":C.descriptor(TASK/"execution_once/OWNER_TERMINAL.json"),
         "owner_cleanup":owner.CLEANUP,"scientific_child_attempts":CHILD_ATTEMPTS}

def submission_main(package_b64,authorization_b64):
 global START,BOOTSTRAP_DEADLINE,SUCCESS,HARD
 START=time.monotonic();BOOTSTRAP_DEADLINE=START+90;SUCCESS=START+590;HARD=START+594
 signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop);timeout_until(BOOTSTRAP_DEADLINE)
 resource.setrlimit(resource.RLIMIT_CPU,(20,961));resource.setrlimit(resource.RLIMIT_AS,(536870912,8589934592))
 resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_FSIZE,(1073741824,1073741824))
 sys.dont_write_bytecode=True
 for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):os.environ[k]="4"
 signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
 need(not (Path.cwd()/"DEC9_CLOUD_SUMMARY.json").exists()
      and not (Path.cwd()/"DEC9_CURRENT_SOURCE_COMPLETE.zip").exists(),"fresh cloud artifacts")
 error=None;details=None;archive=None;code=1
 try:
  package=unpack(package_b64,1048576);authorization=unpack(authorization_b64,131072)
  details=execute_package(package,authorization);code=0
 except BaseException as exc:error={"type":type(exc).__name__,"message":str(exc)[:4096]}
 finally:
  signal.setitimer(signal.ITIMER_REAL,0)
  signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
  # The numerical supervisor owns child cleanup. Never launch or retry here.
  try:
   if OWNER is not None and not OWNER.CLEANED:
    timeout_until(min(HARD,OWNER.HARD));OWNER.cleanup()
   timeout_until(SUCCESS if time.monotonic()<SUCCESS else HARD)
   if TASK is not None and TASK.is_dir():archive=export_artifact(code,error,details)
  except BaseException as exc:
   code=1
   if error is None:error={"type":type(exc).__name__,"message":str(exc)[:4096]}
  try:
   timeout_until(HARD)
   need(code!=0 or time.monotonic()<SUCCESS,"complete success deadline")
   summary={"schema":"hepta.diagnosis-repair.cloud-execution-summary.v1","execution_id":KEY,
    "status":"completed" if code==0 else "failed","exit_code":code,"error":error,"archive":archive,
    "transport_counts_completed":TRANSPORT,"scientific_child_attempts":CHILD_ATTEMPTS,
    "phase_details":details,"owner_cleanup":OWNER.CLEANUP if OWNER is not None else None,
    "provider_resource_profile":"public-ml-600s-work1g-art32m-v1","provider_wall_limit_s":600,
    "complete_success_wall_s":590,"absolute_cleanup_wall_s":594,
    "elapsed_before_summary_fsync_s":time.monotonic()-START,
    "elapsed_kind":"single cloud script interval prefix; not allocation/collection end-to-end",
    "parent_process_cpu_s":time.process_time(),"child_rusage":list(resource.getrusage(resource.RUSAGE_CHILDREN)),
    "end_to_end_workflow_total_s":None,"cost_coverage":"reported_measurements_only",
    "unmeasured":["provider allocation/bind overhead","Python startup before submission_main","collection/release"],
    "prior_ROG_and_metadata_prefixes_not_added":True,"scientific_replay_allowed":False,
    "actual_domain":"public official MNIST current-source adapter","production_adoption_count":0}
   summary_raw=wire(summary);need(len(summary_raw)<=1048576,"summary one MiB cap")
   work_bytes=sum(x["bytes"] for x in all_task_files()) if TASK is not None and TASK.is_dir() else 0
   need(work_bytes+(archive["bytes"] if archive is not None else 0)+len(summary_raw)<=1073741824,"final total including exported ZIP and summary")
   d=write_new(Path.cwd()/"DEC9_CLOUD_SUMMARY.json",summary_raw)
   if time.monotonic()>SUCCESS and code==0:code=1
   print(json.dumps({"exit_code":code,"summary":d,"archive":archive,
    "elapsed_after_summary_fsync_s":time.monotonic()-START,"elapsed_kind":"same cloud script interval after final summary fsync",
    "not_allocation_or_collection_end_to_end":True},sort_keys=True),flush=True)
  except BaseException as exc:
   code=1;print(json.dumps({"status":"failed_finalization","error":str(exc)[:2048]}),flush=True)
  signal.setitimer(signal.ITIMER_REAL,0)
 return code
