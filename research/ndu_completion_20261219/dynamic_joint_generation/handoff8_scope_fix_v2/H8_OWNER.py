"""SOURCE_ONLY: one normal-group handoff worker, complete retained byte collection."""
from fractions import Fraction
import hashlib
import os
from pathlib import Path
import resource
import stat
import subprocess
import sys
import time
import types
ROOT=Path(__file__).resolve().parent
WORK=ROOT.parent
REQUEST="ndu-memory-handoff8-282018-colab-qiqian-v2"
RAW=(ROOT/"H8_IO.py").read_bytes()
if hashlib.sha256(RAW).hexdigest()!="03564d06f6c1f6406b6733dc3b8937dc9f5b48232c65d90fc914324c9166837c": raise RuntimeError("IO pin")
io=types.ModuleType("handoff_io_owner");io.__file__=str(ROOT/"H8_IO.py")
exec(compile(RAW,io.__file__,"exec"),io.__dict__)
STREAMS=("H8_WORKER_STDOUT.txt","H8_WORKER_STDERR.txt")
ADMISSION=("H8_ADMISSION.json","H8_RUN_FREEZE.json","H8_NORMAL_REQUEST.original.json",
"H8_INPUT_ATTESTATION.original.json","H8_RESOURCE_ATTESTATION.original.json",
"H8_SUBMITTED_SOURCE.original.py","H8_PUBLIC_SOURCES.json")


def emit(value,stream):
  raw=io.encode(value);io.need(len(raw)<=1048576,"terminal cap")
  io.write_all(stream.fileno(),raw);stream.flush()


def files(root):
  names=set();total=0
  for base,dirs,items in os.walk(root,followlinks=False):
    for name in dirs+items:
      path=Path(base)/name;info=path.lstat()
      io.need(info.st_uid==os.geteuid() and not info.st_mode&0o077 and not stat.S_ISLNK(info.st_mode),
          "owned ordinary private tree")
      if name in items:
        io.need(stat.S_ISREG(info.st_mode) and info.st_nlink==1,"regular single-link output")
        names.add(path.relative_to(root).as_posix());total+=info.st_size
  return names,total


def environment():
  value=dict(PATH="/usr/local/bin:/usr/bin:/bin",LANG="C.UTF-8",PYTHONIOENCODING="utf-8",
       PYTHONDONTWRITEBYTECODE="1",CUDA_VISIBLE_DEVICES="")
  for key in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS",
        "VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS","RAYON_NUM_THREADS","HF_HUB_OFFLINE","TRANSFORMERS_OFFLINE"):
    value[key]="1"
  return value


def accept(tree,worker,binding):
  io.need(tree["schema"]=="hepta.memory-handoff8.actual-retained-tree.v1","new saved schema")
  r=tree["retained"];q=tree["qualification_return"]
  io.need(type(q) is dict and q==worker["candidate_return"] and q["status"]==r["status"]=="PASS","actual return join")
  io.need(tuple(r["cases"])==tuple("H"+str(i) for i in range(8)) and
      all(x["status"]=="PASS" for x in r["cases"].values()),"eight saved cases")
  baseline=r["parameters_before"];actual={}
  for name,raw in baseline["raw"].items():
    identity=baseline["identities"][name];count=1
    for dim in identity["shape"]:
      io.need(type(dim) is int and dim>0,"tensor shape");count*=dim
    io.need(type(raw) is bytes and len(raw)==count*8 and identity["dtype"]=="torch.float64"
     and identity["device"]=="cpu" and io.pin(raw)["sha256"]==identity["sha256"],"actual48 words")
    actual[name]=identity
  io.need(len(actual)==48 and actual==binding["tensor_identities"]
      and sum(map(len,baseline["raw"].values()))==3583104,"original48 registry/raw")
  io.need(len(r["parameters_after"])==8 and all(x["values_equal"] and x["versions_equal"] and
   x["identities"]==actual and x["versions"]==baseline["versions"] and
   x["raw_reference"]=="parameters_before.raw" and x["deduplicated_after_full_bytes_comparison"]
   for x in r["parameters_after"]),"actual full-byte comparisons before parameter dedup")
  io.need(r["verification_work"]["parameter_copy_bytes"]==32247936 and
      r["verification_work"]["parameter_snapshots"]==9 and
      r["verification_work"]["tensor_capture_bytes"]<=2097152 and
    r["verification_work"]["extra_contiguous_bytes"]<=r["verification_work"]["tensor_capture_bytes"],"extra observation work")
  io.need(q["method_calls"]==r["candidate_call_counts"]==dict(started=58,returned=54,raised=4)
   and q["episode_calls"]==r["episode_counts"]==dict(tick_started=17,tick_returned=5,tick_raised=12,
    stop_started=8,stop_returned=5,stop_raised=3)
   and q["hooks"]==r["hooks"]==dict(block_started=16,block_returned=16,decoder_started=8,
    decoder_returned=8,forbidden_encoder=0,forbidden_head=0),"saved complete prefix counts")
  reports=[s["report"] for case in r["cases"].values() for s in case["streams"].values()]
  for field,target in (("work_completed",q["work_completed"]),("work_started",q["work_started"])):
    io.need({k:sum(v[field][k] for v in reports) for k in target}==target,"all actual reports sum")
  io.need(len(reports)==15 and sum(len(v["events"]) for v in reports)==57,"all stream/event evidence")
  io.need(q["model_encoding_replayed"] is False and r["original_parent_source_reexecuted"] is False
   and all(q[k]==0 for k in ("target_reads","risk_calls","H_calls","backward","optimizer")),
   "no parent replay/evaluation")
  for report in reports:
    cost=Fraction(*map(int,report["completed_operation_fee"]))
    io.need(cost==Fraction(sum(report["work_completed"].values()),1048576)
     and report["prepaid_shared_model_fee"]==["0","1"],"retained original tariff")
  io.need(q["source_after"]==q["source_before"] if "source_after" in q else
      r["source_after"]==r["source_before"],"scientific source identity")
  return dict(status="PASS",actual_parameters=48,parameter_bytes=3583104,cases=8,streams=15,
   events=57,raw_storage_reconstructed=True,saved_only_no_model=True,normal_collection_completed_here=False)


def main():
  begun=time.monotonic();deadline=begun+420;os.umask(0o077)
  r=dict(schema="hepta.memory-handoff8.owner-result.v1",request_id=REQUEST,status="FAILED",
   first_error=None,secondary_errors=[],cleanup_errors=[],retention_errors=[],source_errors=[],input_errors=[],
   source_before={},source_after={},input_before={},input_after={},admission_before={},admission_after={},
   normal_before={},normal_after={},child_launch_attempts=0,child_pid=None,child_exit=None,
   launch_outcome="NOT_ATTEMPTED",terminal_observed=False,cleanup_attempted=False,timed_out=False,
   streams={},saved_accepted=False,process_tree_quiescence_proved=False,provider_stop_requires_normal_receipt=True)
  child=None;streams={};freeze=contract=None;specs=ads=ins=norm={};input_root=interpreter=None
  def first(error,stage):
    item=dict(stage=stage,error=io.issue(error))
    if r["first_error"] is None:r["first_error"]=item
    else:r["secondary_errors"].append(item)
  try:
    io.need(len(sys.argv)==2 and len(sys.argv[1])==64,"run hash")
    raw,observed=io.read(WORK/"H8_RUN_FREEZE.json",262144,private=True)
    io.need(io.pin(raw)["sha256"]==sys.argv[1],"run pin")
    freeze=io.unique_json(raw);r["freeze_before"]=observed;specs=freeze["sources"]
    io.need(freeze["schema"]=="hepta.memory-handoff8.private-colab-run-freeze.v1" and
     freeze["request_id"]==REQUEST and freeze["runtime_root"]==str(ROOT) and
     ROOT.name=="handoff8_runtime_v1" and WORK.name=="work" and str(WORK).startswith("/content/"),"normal root")
    contract=io.unique_json(io.read(ROOT/"EXECUTION_CONTRACT.json",65536,
                   specs["EXECUTION_CONTRACT.json"],private=True)[0])
    io.need(contract["request_id"]==REQUEST and contract["owner_wall_seconds"]==420 and
     contract["worker_wall_seconds"]==300 and contract["cleanup_seconds"]==10,"frozen lifecycle")
    io.need(sys.implementation.name=="cpython" and list(sys.version_info[:2]) in contract["allowed_cpython_minor"]
     and sys.platform=="linux" and sys.byteorder=="little" and sys.flags.isolated==sys.flags.no_site==1
     and sys.dont_write_bytecode,"-I -S -B owner")
    io.need(io.rlimits()==contract["owner_limits"] and len(os.sched_getaffinity(0))==1
     and os.getpriority(os.PRIO_PROCESS,0)>=15,"limits/CPU")
    process=dict(pid=str(os.getpid()),pgid=str(os.getpgrp()),sid=str(os.getsid(0)))
    io.need(process==freeze["normal_process"] and os.getpid()==os.getpgrp()==os.getsid(0),"normal PGID")
    r["process"]=process;r["limits"]=io.rlimits()
    io.need(files(ROOT)[0]==set(specs) and io.snapshot(ROOT,specs,r["source_before"],r["source_errors"],"before")
     and r["source_before"]==freeze["source_observations"],"all source before")
    ads=freeze["admission_sources"]
    io.need(set(ads)==set(ADMISSION)-{"H8_RUN_FREEZE.json"} and
     io.snapshot(WORK,ads,r["admission_before"],r["source_errors"],"admission_before"),"admission files")
    admitted=io.unique_json(io.read(WORK/"H8_ADMISSION.json",262144,ads["H8_ADMISSION.json"],private=True)[0])
    io.need(admitted["request_id"]==REQUEST and admitted["runtime_root"]==str(ROOT) and
     admitted["normal_process"]==process and admitted["private_input_root"]==freeze["private_input_root"]
     and admitted["source_files"]==specs and admitted["normal_identity"]==freeze["normal_identity"],"admission binding")
    norm=freeze["normal_originals"]
    io.need(set(norm)=={"code","request","input_attestation","resource_attestation"},"normal originals")
    for name,v in norm.items():
      _,r["normal_before"][name]=io.read(Path(v["path"]),v["maximum"],v["pin"],private=v["private"])
      io.need(r["normal_before"][name]==v["observation"],"normal unchanged")
    interpreter=Path(sys.executable).resolve(strict=True)
    r["interpreter_before"]=io.file_identity(interpreter,20*1048576)
    io.need(r["interpreter_before"]==freeze["interpreter"],"actual interpreter")
    input_root=Path(freeze["private_input_root"])
    io.need(input_root==WORK.parent/"inputs","normal inputs")
    ins={v["name"]:{k:v[k] for k in ("bytes","sha256")} for v in contract["private_input_files"]}
    io.need(len(ins)==6 and set(p.name for p in input_root.iterdir())==set(ins)
     and io.snapshot(input_root,ins,r["input_before"],r["input_errors"],"before"),"six inputs before")
    io.need(set(p.name for p in WORK.iterdir())==set(ADMISSION)|
     {ROOT.name,"hepta-input-attestation.json","hepta-process-resources.json"},"fresh output namespace")
    fs=os.statvfs(WORK)
    io.need(fs.f_bavail*fs.f_frsize>=contract["fresh_free_bytes_required"],"retention space")
    io.need(time.monotonic()<deadline-340,"admission leaves worker/cleanup/finalization window")
    command=[str(interpreter),*contract["worker_flags"],str(ROOT/"H8_WORKER.py"),sys.argv[1]]
    r["command"]=command
    io.new_json(WORK/"H8_OWNER_START.json",dict(request_id=REQUEST,command=command,process=process,
     source_before=r["source_before"],input_before=r["input_before"],interpreter=r["interpreter_before"]),262144)
    for name in STREAMS: streams[name]=open(WORK/name,"xb",buffering=0)
    io.fsync_dir(WORK)
    r["child_launch_attempts"]=1;r["launch_outcome"]="POPEN_ATTEMPTED_OUTCOME_UNKNOWN"
    child=subprocess.Popen(command,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=streams[STREAMS[0]],
     stderr=streams[STREAMS[1]],close_fds=True,start_new_session=False,env=environment())
    r["child_pid"]=child.pid;r["launch_outcome"]="PID_OBSERVED"
    try:
      r["child_exit"]=child.wait(timeout=max(.001,min(deadline-60,time.monotonic()+300)-time.monotonic()))
      r["terminal_observed"]=True
    except subprocess.TimeoutExpired:
      r["timed_out"]=True;raise RuntimeError("worker wait exceeded")
  except BaseException as error:first(error,"main")
  finally:
    if child is not None:
      r["child_pid"]=child.pid
      if not r["terminal_observed"]:
        r["cleanup_attempted"]=True;end=min(deadline,time.monotonic()+10)
        try:
          code=child.poll()
          if code is None:
            child.terminate()
            try:code=child.wait(timeout=max(.001,min(4,end-time.monotonic())))
            except subprocess.TimeoutExpired:
              child.kill();code=child.wait(timeout=max(.001,end-time.monotonic()))
          r["child_exit"]=code;r["terminal_observed"]=code is not None
        except BaseException as error:r["cleanup_errors"].append(io.issue(error))
    for name,stream in streams.items():
      try:stream.flush();os.fsync(stream.fileno())
      except BaseException as error:r["retention_errors"].append(dict(file=name,stage="flush/fsync",error=io.issue(error)))
      try:stream.close()
      except BaseException as error:r["retention_errors"].append(dict(file=name,stage="close",error=io.issue(error)))
    r["streams_closed"]=len(streams)==2 and all(s.closed for s in streams.values())
    usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    r["child_usage"]=dict(user=usage.ru_utime,system=usage.ru_stime,max_rss_kib=usage.ru_maxrss)
    if specs:io.snapshot(ROOT,specs,r["source_after"],r["source_errors"],"after")
    if input_root is not None and ins:
      try:io.need(set(p.name for p in input_root.iterdir())==set(ins),"input namespace after")
      except BaseException as error:r["input_errors"].append(io.issue(error))
      io.snapshot(input_root,ins,r["input_after"],r["input_errors"],"after")
    if ads:io.snapshot(WORK,ads,r["admission_after"],r["source_errors"],"admission_after")
    for name,v in norm.items():
      try:_,r["normal_after"][name]=io.read(Path(v["path"]),v["maximum"],v["pin"],private=v["private"])
      except BaseException as error:r["source_errors"].append(dict(name=name,error=io.issue(error)))
    if interpreter is not None:
      try:
        r["interpreter_after"]=io.file_identity(interpreter,20*1048576)
        io.need(r["interpreter_before"]==r["interpreter_after"],"interpreter after")
      except BaseException as error:r["source_errors"].append(io.issue(error))
    if freeze is not None:
      try:
        _,r["freeze_after"]=io.read(WORK/"H8_RUN_FREEZE.json",262144,io.pin(raw),private=True)
        io.need(r["freeze_before"]==r["freeze_after"],"run after")
      except BaseException as error:r["source_errors"].append(io.issue(error))
    r["source_equal"]=bool(specs) and r["source_before"]==r["source_after"] and not r["source_errors"]
    r["input_equal"]=bool(ins) and r["input_before"]==r["input_after"] and not r["input_errors"]
    r["admission_equal"]=bool(ads) and r["admission_before"]==r["admission_after"] and r["normal_before"]==r["normal_after"] and not r["source_errors"]
    if r["terminal_observed"] and len(streams)==2 and contract is not None:
      data={}
      for name in STREAMS:
        try:
          data[name],r["streams"][name]=io.read(WORK/name,4194304,private=True)
          io.need(len(data[name])<=contract["accepted_worker_stream_bytes"],"stream acceptance cap")
        except BaseException as error:r["retention_errors"].append(dict(file=name,error=io.issue(error)))
      try:
        terminal=io.unique_json(data[STREAMS[0]].splitlines()[-1])
        worker=io.unique_json(io.read(WORK/"H8_WORKER_RESULT.json",1048576,private=True)[0])
        r["worker_terminal"]=terminal;r["worker_result"]=worker
        if worker["status"]!="PASS":
          item=dict(stage="worker",error=worker["first_error"])
          if r["first_error"] is None:r["first_error"]=item
          else:r["secondary_errors"].append(item)
        io.need(terminal["schema"]=="hepta.memory-handoff8.worker-terminal.v1" and
         all(terminal[k]==worker[k] for k in ("status","candidate_calls_started",
           "candidate_calls_returned","actual_prefix")),"stdout/result prefix")
        index=io.unique_json(io.read(WORK/"H8_EVIDENCE_INDEX.json",4194304,private=True)[0])
        tree,r["storage_join"]=io.recover_saved_tree(WORK,index)
        binding=io.unique_json(io.read(ROOT/"ORIGINAL_CONTEXT_BINDING.json",65536,
         specs["ORIGINAL_CONTEXT_BINDING.json"],private=True)[0])
        io.need(worker["source_before"]==worker["source_after"]==r["source_before"]
         and worker["input_before"]==worker["input_after"]==r["input_before"],"independent identities")
        if worker["status"]=="PASS":
          r["scientific_join"]=accept(tree,worker,binding)
          r["saved_accepted"]=True
      except BaseException as error:r["retention_errors"].append(dict(stage="saved_join",error=io.issue(error)))
    else:r["live_output_read_skipped"]=True
    r["elapsed"]=time.monotonic()-begun
    r["status"]="PASS" if (r["child_launch_attempts"]==1 and r["terminal_observed"] and r["child_exit"]==0
     and not r["timed_out"] and r["source_equal"] and r["input_equal"] and r["admission_equal"]
     and r["saved_accepted"] and r["streams_closed"] and not r["first_error"] and not r["secondary_errors"]
     and not r["cleanup_errors"] and not r["retention_errors"] and r["elapsed"]<=420) else "FAILED"
    if contract is not None:
      try:
        names,total=files(WORK)
        io.need(names=={ROOT.name+"/"+n for n in specs}|(set(contract["artifact_caps"])-{"H8_OWNER_RESULT.json"}),
            "complete source/output namespace")
        for name,cap in contract["artifact_caps"].items():
          if name!="H8_OWNER_RESULT.json":io.need((WORK/name).lstat().st_size<=cap,"artifact cap "+name)
        io.need(total+1048576<=contract["work_regular_file_cap"],"aggregate output reserve")
        r["owned_bytes_before_result"]=total
      except BaseException as error:r["status"]="FAILED";first(error,"final_namespace")
    r["elapsed"]=time.monotonic()-begun
    if r["elapsed"]>420:r["status"]="FAILED"
    try:io.new_json(WORK/"H8_OWNER_RESULT.json",r,1048576)
    except BaseException as error:r["status"]="FAILED";first(error,"retain_result")
    terminal={k:r.get(k) for k in ("status","first_error","secondary_errors","cleanup_errors","retention_errors",
     "child_launch_attempts","child_pid","child_exit","terminal_observed","saved_accepted","elapsed")}
    terminal.update(schema="hepta.memory-handoff8.owner-terminal.v1",process_tree_quiescence_proved=False)
    try:emit(terminal,sys.stdout.buffer)
    except BaseException as error:
      r["status"]="FAILED";terminal["status"]="FAILED";terminal["output_error"]=io.issue(error)
      try:emit(terminal,sys.stderr.buffer)
      except BaseException:pass
  return 0 if r["status"]=="PASS" else 1


if __name__=="__main__":raise SystemExit(main())
