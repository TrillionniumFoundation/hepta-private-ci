# ARCHIVE_B64, ARCHIVE_SHA256, PACKAGE_CONTENTS and PROTOCOL_SHA256 are frozen above.
import base64,hashlib,io,json,os,resource,signal,subprocess,sys,time,traceback,zipfile
from pathlib import Path
sys.dont_write_bytecode=True
KEY="wsp601614-belief49-head50-colab-20261220-v1"
def need(v,m):
 if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def encoded(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def save(path,x):
 b=encoded(x);need(len(b)<=4194304,"bounded supervisor receipt")
 with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
def gate():
 for k,v in ((resource.RLIMIT_CPU,(45,46)),(resource.RLIMIT_AS,(1073741824,1073741824)),
 (resource.RLIMIT_FSIZE,(4194304,4194304)),(resource.RLIMIT_NOFILE,(64,64)),(resource.RLIMIT_CORE,(0,0))):
  resource.setrlimit(k,v)
 available=sorted(os.sched_getaffinity(0));need(bool(available),"one available CPU")
 os.sched_setaffinity(0,{available[0]});prior=os.getpriority(os.PRIO_PROCESS,0)
 need(prior<=15,"do not raise inherited priority")
 if prior<15:os.nice(15-prior)
def reaped_cpu():
 v=resource.getrusage(resource.RUSAGE_CHILDREN);return v.ru_utime+v.ru_stime
def output_archive(root,assets):
 paths=[]
 for path in sorted(root.rglob("*")):
  if path.is_file() and assets not in path.parents and path.name not in ("OUTPUTS.zip","SUPERVISOR_RESULT.json"):
   need(not path.is_symlink() and path.stat().st_size<=4194304,"bounded actual output")
   paths.append(path)
 data={str(path.relative_to(root)):path.read_bytes() for path in paths}
 need(sum(map(len,data.values()))+32768<=8388608,"original aggregate output budget")
 manifest={"schema":"hepta.belief49-head50-fixed-output-archive.v1","scientific_key":KEY,
 "all_actual_output_files_included":True,"exclusions":["inputs/","OUTPUTS.zip","SUPERVISOR_RESULT.json"],
 "input_package_sha256":ARCHIVE_SHA256,"scientific_protocol_sha256":PROTOCOL_SHA256,
 "files":[{"path":name,"bytes":len(b),"sha256":sha(b)} for name,b in sorted(data.items())]}
 data["ARCHIVE_MANIFEST.json"]=encoded(manifest)
 stream=io.BytesIO()
 with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for name,b in sorted(data.items()):z.writestr(name,b)
 raw=stream.getvalue();need(len(raw)<=8388608,"fixed archive eight MiB cap")
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  need(sorted(z.namelist())==sorted(data),"all output archive names")
  for name,b in data.items():need(z.read(name)==b,"all archived original bytes")
 with (root/"OUTPUTS.zip").open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 return {"path":"OUTPUTS.zip","bytes":len(raw),"sha256":sha(raw),"members":len(data),
 "all_actual_output_files_included":True,"all_archive_bytes_verified":True,"manifest":manifest}
def fallback_archive(root,error):
 path=root/"OUTPUTS.zip"
 if path.exists():return {"path":"OUTPUTS.zip","all_actual_output_files_included":False,
 "fallback_refused_existing_archive":True,"error":error}
 payload=encoded({"schema":"hepta.belief49-head50-archive-incomplete.v1","scientific_key":KEY,
 "all_actual_output_files_included":False,"error":error,"automatic_retry":False,
 "unarchived_original_files_remain_at_runtime":True})
 stream=io.BytesIO()
 with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_DEFLATED) as z:z.writestr("ARCHIVE_INCOMPLETE.json",payload)
 raw=stream.getvalue();need(len(raw)<=8388608,"bounded incomplete archive")
 with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 return {"path":"OUTPUTS.zip","bytes":len(raw),"sha256":sha(raw),"members":1,
 "all_actual_output_files_included":False,"all_archive_bytes_verified":False}
def run():
 os.umask(0o077);started=time.monotonic();cpu=time.process_time();usage_before=reaped_cpu()
 root=Path.cwd()/KEY;root.mkdir(mode=0o700,exist_ok=False)
 assets=root/"inputs";out=root/"scientific"
 proc=None;code=None;timed_out=False;errors=[];inputs_complete=False;unchanged=False;child=None;archive=None
 phase="created_root";dispatch_attempted=False
 try:
  assets.mkdir(mode=0o700);out.mkdir(mode=0o700)
  save(root/"CONTROLLER_INTENT.json",{"scientific_key":KEY,"archive_sha256":ARCHIVE_SHA256,
  "protocol_sha256":PROTOCOL_SHA256,"maximum_scientific_children":1,"maximum_LP_calls":0,
  "maximum_actual_head_calls":50,"automatic_retry":False,"physical_venue":"normal_colab_inline_runtime"})
  phase="inline_input_verification"
  raw=base64.b64decode(ARCHIVE_B64,validate=True);need(sha(raw)==ARCHIVE_SHA256,"complete inline input archive SHA")
  need(len(raw)<=196608 and len(PACKAGE_CONTENTS)==16,"bounded source/data package")
  with zipfile.ZipFile(io.BytesIO(raw)) as z:
   names=z.namelist();need(len(names)==len(set(names))==16 and set(names)==set(PACKAGE_CONTENTS),"exact package members")
   need(sum(x["bytes"] for x in PACKAGE_CONTENTS.values())<=1048576,"bounded package expansion")
   for name,item in sorted(PACKAGE_CONTENTS.items()):
    need(Path(name).name==name and name not in (".",".."),"safe package leaf")
    info=z.getinfo(name);need(info.file_size==item["bytes"] and not info.flag_bits&1,"member extent")
    b=z.read(name);need(sha(b)==item["sha256"],"member identity")
    target=assets/name
    with target.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    need(target.read_bytes()==b,"transport original bytes");target.chmod(0o400)
  need(sha((assets/"PROTOCOL_FROZEN.json").read_bytes())==PROTOCOL_SHA256,"protocol identity")
  p=json.loads((assets/"PROTOCOL_FROZEN.json").read_bytes())
  need(p["scientific_key"]==KEY and p["maximum_new_LP_calls"]==0 and p["maximum_candidate_head_calls"]==50 and p["maximum_new_candidates"]==0,"same fixed candidate actual50 contract")
  inputs_complete=True
  save(root/"INPUTS_VERIFIED.json",{"archive_sha256":ARCHIVE_SHA256,"contents":PACKAGE_CONTENTS,
  "all_bytes_verified":True,"scientific_child_started":False})
  command=[sys.executable,"-I","-B",str(assets/"head50_candidate.py"),str(assets/"PROTOCOL_FROZEN.json"),PROTOCOL_SHA256]
  env={k:os.environ[k] for k in ("PATH","LANG","LC_ALL","LD_LIBRARY_PATH") if k in os.environ}
  env.update(PYTHONDONTWRITEBYTECODE="1",OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMEXPR_NUM_THREADS="1",VECLIB_MAXIMUM_THREADS="1",BLIS_NUM_THREADS="1")
  phase="scientific_child_dispatch";child_start=time.monotonic();dispatch_attempted=True
  with (root/"child_stdout.log").open("xb") as stdout,(root/"child_stderr.log").open("xb") as stderr:
   proc=subprocess.Popen(command,cwd=out,env=env,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
   close_fds=True,start_new_session=True,preexec_fn=gate)
   phase="scientific_child_running"
   try:proc.wait(timeout=max(0,60-(time.monotonic()-child_start)))
   except subprocess.TimeoutExpired:
    timed_out=True
    if proc.poll() is None:os.killpg(proc.pid,signal.SIGKILL)
    proc.wait(timeout=2)
   code=proc.returncode;phase="scientific_child_ended"
 except BaseException as e:
  errors.append({"phase":phase,"type":type(e).__name__,"message":str(e)})
  if proc is not None and proc.poll() is None:
   try:os.killpg(proc.pid,signal.SIGKILL);proc.wait(timeout=2);code=proc.returncode
   except BaseException as e2:errors.append({"phase":"child_termination","type":type(e2).__name__,"message":str(e2)})
 finally:
  if inputs_complete:
   try:
    for name,item in PACKAGE_CONTENTS.items():
     b=(assets/name).read_bytes();need(len(b)==item["bytes"] and sha(b)==item["sha256"],"post input source pin")
    unchanged=True
   except BaseException as e:errors.append({"phase":"post_pin_verification","type":type(e).__name__,"message":str(e)})
  if (out/"RESULT.json").is_file():
   try:
    need((out/"RESULT.json").stat().st_size<=4194304,"bounded scientific result")
    child=json.loads((out/"RESULT.json").read_bytes())
   except BaseException as e:errors.append({"phase":"result_readback","type":type(e).__name__,"message":str(e)})
  try:
   save(root/"INPUT_PACKAGE_REFERENCE.json",{"archive_sha256":ARCHIVE_SHA256,"protocol_sha256":PROTOCOL_SHA256,
   "candidate_origin_complete_library":"libfile_fde3_f-661d1abb19048191b4360cd0c2475b83_8da960a3c0b48191a74898256d846263",
   "complete_source_inputs_embedded_in_frozen_inline_source":True,
   "contents":PACKAGE_CONTENTS,"raw_inputs_in_output_archive":False})
   save(root/"COLLECTION_STATUS.json",{"scientific_key":KEY,"last_phase":phase,
   "dispatch_attempted":dispatch_attempted,"child_started":proc is not None,
   "child_stopped":proc is not None and proc.poll() is not None,"child_exit_code":code,"timed_out":timed_out,
   "input_sources_unchanged":unchanged,"errors":errors,"automatic_retry":False})
   archive=output_archive(root,assets)
  except BaseException as e:
   error={"phase":"complete_output_archive","type":type(e).__name__,"message":str(e)}
   errors.append(error)
   try:archive=fallback_archive(root,error)
   except BaseException as e2:errors.append({"phase":"fallback_output_archive","type":type(e2).__name__,"message":str(e2)})
 usage_after=reaped_cpu()
 complete=bool(code==0 and not timed_out and not errors and unchanged and isinstance(child,dict)
 and child.get("scientific_completed") is True and proc is not None and proc.poll() is not None
 and isinstance(archive,dict) and archive.get("all_actual_output_files_included") is True
 and archive.get("all_archive_bytes_verified") is True)
 result={"schema":"hepta.belief49-head50-normal-colab-inline-envelope.v1","scientific_key":KEY,
 "scientific_completed":complete,"child_started":proc is not None,"child_stopped":proc is not None and proc.poll() is not None,
 "dispatch_attempted":dispatch_attempted,"child_exit_code":code,"timed_out":timed_out,"errors":errors,
 "source_inputs_unchanged":unchanged,"maximum_children":1,"automatic_retry":False,
 "physical_venue":"normal_colab_inline_runtime","wall_seconds":time.monotonic()-started,
 "supervisor_process_CPU_delta_seconds":time.process_time()-cpu,
 "parent_reaped_children_CPU_before_seconds":usage_before,"parent_reaped_children_CPU_after_seconds":usage_after,
 "parent_reaped_children_CPU_delta_seconds":usage_after-usage_before,
 "parent_reaped_children_CPU_scope":"Parent RUSAGE_CHILDREN delta may include other reaped children; not an exclusive per-pid measurement.",
 "worker_CPU_seconds":None if child is None else child.get("CPU_seconds"),
 "scientific_result_status":None if child is None else child.get("status"),"output_archive":archive,
 "maximum_actual_head_calls_in_this_phase":50,"actual_head_calls_completed":None if child is None else child.get("counts",{}).get("row_heads_completed"),
 "actual_same50_all_targets_passed":False if child is None else child.get("actual_same50_all_targets_passed",False),"deployment_eligible":False,
 "normal_collect_artifacts":["OUTPUTS.zip","SUPERVISOR_RESULT.json"]}
 save(root/"SUPERVISOR_RESULT.json",result)
 print(json.dumps({"scientific_key":KEY,"scientific_completed":complete,"child_exit_code":code,
 "status":result["scientific_result_status"],"timed_out":timed_out,"errors":errors,
 "result":str(root/"SUPERVISOR_RESULT.json"),"output_archive":None if archive is None else
 {k:archive.get(k) for k in ("path","bytes","sha256","all_actual_output_files_included")}},sort_keys=True),flush=True)
 return 0 if complete else 2
try:
 EXIT_CODE=run()
except BaseException:
 traceback.print_exc();EXIT_CODE=2
if EXIT_CODE:raise RuntimeError("frozen B49 candidate actual50 run did not complete; preserve original key and artifacts")
