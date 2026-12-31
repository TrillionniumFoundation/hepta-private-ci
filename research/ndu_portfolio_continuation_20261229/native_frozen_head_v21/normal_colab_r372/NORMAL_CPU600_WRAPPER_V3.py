#!/usr/bin/env python3
"""One frozen native-head v2.1 menu through the normal private Colab CPU600 profile."""
from pathlib import Path,PurePosixPath
import hashlib,io,json,os,resource,signal,stat,subprocess,sys,time,traceback,zipfile
os.umask(0o077)
INPUT_NAME="native_head_v21_inputs.private.zip"
INPUT_PIN={"bytes":768569,"sha256":"813ebe14c85655657b7836647c30426070bb93df3cf08dc02c331ed35b6a26d1"}
EXPECTED={"BUILD_RECEIPT.json":{"bytes":8174,"sha256":"312cd38aea5c14a19282cc6b68bfa3cb91da173574516ed4bee20e40dc71ab66"},"fixtures/development_inputs.bin":{"bytes":240715,"sha256":"ea7433fb6da645255eabed3b2ef3540fdb44fcc0e01ddad47335bb6cbd8430d6"},"fixtures/holdout16.golden":{"bytes":116400,"sha256":"e6d801736a500968ce56614589357055295d47011ea5cc9ec6c7beed1f13fb86"},"fixtures/trained_raw.hcsnq":{"bytes":1526,"sha256":"143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299"},"head_capture":{"bytes":1312880,"sha256":"24552ebf6560f165369acdf05eda340c7fe446a9d39072e5dd9a5264b54dbd02"},"source/COMMIT_PLAN.md":{"bytes":1053,"sha256":"bbff5ddc87a6cb13e3d6dad545872d269498d2d4a53709a755d3509166d0481a"},"source/HEAD_MENU.json":{"bytes":4101,"sha256":"d585a67877db3642ca7966d644492d51049ffccac71da87b52146a5fb3ecf155"},"source/IMPLEMENTATION_ZH.md":{"bytes":5738,"sha256":"86fc4b7ce5a669b340f33797fef8ebc3b6b1b9bda0ae17168a2764570c9330a4"},"source/OWNER_V21_ADDENDUM_ZH.md":{"bytes":2682,"sha256":"005c59e5c8d7452038f31cb5285b788c41a2e59a668fca4defd7a75911b702a6"},"source/OWNER_V2_ADDENDUM_ZH.md":{"bytes":2456,"sha256":"d193850d76d70d8d76ac7a569987db760928d9d892acc18203d19165434d14c8"},"source/README.md":{"bytes":2422,"sha256":"77a5b0e4ee021cdb49fc685674d3dd8847dea0f775a88dde750fa4839485d7f3"},"source/SOURCE_PINS.json":{"bytes":2116,"sha256":"c1542381e12a33d57269227eb1c228d3f7b05c9d28340a1869101443f4e4c218"},"source/THEOREM_ZH.md":{"bytes":11385,"sha256":"64d83f853e71e4be635d23e12e10607a9d55ea78280c31486f9c02ee19f2c53e"},"source/UPSTREAM_PINS.json":{"bytes":392,"sha256":"4f0eacedb9ea1238e45d221d7de93391ab4311a4509064034c1dd375cff4e920"},"source/capture.rs":{"bytes":4294,"sha256":"7ca3708252675605cde915aaafbf8e3f40b42ab6db64da697c651d5ff72555c4"},"source/hcsn_qvi.rs":{"bytes":18313,"sha256":"dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28"},"source/head_certificate.py":{"bytes":6742,"sha256":"4e1adc6c4f9530fc6e20baf77cde5fca01da25780aa1718e1d71213157c6f117"},"source/head_contract.py":{"bytes":5336,"sha256":"edb35a47dbe1123df6fc606404d187152ad64eb4bf8932b6a75417feb1bf23fc"},"source/head_math.py":{"bytes":6224,"sha256":"da2963466911f8050248b26fd79d51be5aeb54f71a0cc8fbff72d40fc5265e85"},"source/head_negatives.py":{"bytes":2999,"sha256":"12b84f19787c00416288a81e8b3c74e1e388114aa2cd2340b2143174a03cd72a"},"source/run_head.py":{"bytes":19272,"sha256":"c556978ae181826a2c6b23329d215d9a38d164499e941492099c908489e1ec05"}}
PART=2*1024*1024
SLOTS=7
MAX_DATA=12*1024*1024
MAX_LOG=256*1024
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def write(p,b,create=False):
 with p.open("xb" if create else "wb") as f:
  if f.write(b)!=len(b):raise OSError("short write "+p.name)
  f.flush();os.fsync(f.fileno())
 if p.read_bytes()!=b:raise OSError("full readback "+p.name)
def dump(p,j,create=False):write(p,(json.dumps(j,sort_keys=True,indent=2)+"\n").encode(),create)
def filebytes(p,limit):
 s=p.lstat()
 if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or s.st_size>limit:raise ValueError("regular bounded single-link file "+str(p))
 return p.read_bytes()
def error(stage,e):
 item={"stage":stage,"type":type(e).__name__}
 try:item["message"]=str(e)
 except BaseException as failed:item["message_format_error_type"]=type(failed).__name__
 try:item["traceback"]="".join(traceback.format_exception(type(e),e,e.__traceback__))
 except BaseException as failed:item["traceback_format_error_type"]=type(failed).__name__
 return item
def limits():
 resource.setrlimit(resource.RLIMIT_CPU,(500,505))
 resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,8*1024**3))
 resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,4*1024**2))
def stage(archive,target):
 if any(v["bytes"]>4*1024**2 for v in EXPECTED.values()):raise ValueError("normal profile input file cap")
 raw=filebytes(archive,4*1024**2)
 if pin(raw)!=INPUT_PIN:raise ValueError("input archive identity")
 target.mkdir(mode=0o700)
 with zipfile.ZipFile(archive) as z:
  if len(z.infolist())!=len(EXPECTED) or sorted(z.namelist())!=sorted(EXPECTED):raise ValueError("complete input members")
  for info in z.infolist():
   rel=PurePosixPath(info.filename)
   if rel.is_absolute() or ".." in rel.parts or "\\" in info.filename or not stat.S_ISREG(info.external_attr>>16):raise ValueError("member path/type")
   if info.file_size!=EXPECTED[info.filename]["bytes"]:raise ValueError("member declared size")
   b=z.read(info)
   if pin(b)!=EXPECTED[info.filename]:raise ValueError("member pin "+info.filename)
   p=target.joinpath(*rel.parts);p.parent.mkdir(mode=0o700,parents=True,exist_ok=True);write(p,b,True)
 (target/"head_capture").chmod(0o700)
 b=json.loads((target/"BUILD_RECEIPT.json").read_text())
 if (b["passed"] is not True or b["errors"] or b["compiler_returncode"]!=0 or b["source_unchanged"] is not True or b["statically_linked_no_interpreter"] is not True or b["candidate_executions"]!=0 or b["model_forward_calls"]!=0 or b["binary_pin"]!=EXPECTED["head_capture"]):
  raise ValueError("external build receipt contract")
def pack_outputs(output,work,slots,rec):
 if not output.is_dir():raise ValueError("candidate output directory missing")
 members={}
 for p in sorted(output.iterdir()):
  raw=filebytes(p,4*1024**2)
  members[p.name]=pin(raw)
 if sum(x["bytes"] for x in members.values())>MAX_DATA:raise ValueError("candidate total artifact cap")
 buffer=io.BytesIO()
 with zipfile.ZipFile(buffer,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for n,ex in members.items():
   b=filebytes(output/n,4*1024**2)
   if pin(b)!=ex:raise ValueError("candidate output changed while packaging")
   info=zipfile.ZipInfo(n,(2020,1,1,0,0,0));info.create_system=3;info.external_attr=(stat.S_IFREG|0o600)<<16;info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,b)
 raw=buffer.getvalue()
 if len(raw)>SLOTS*PART:raise ValueError("transport archive cap")
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  if sorted(z.namelist())!=sorted(members):raise ValueError("packaged artifact members")
  for n,ex in members.items():
   if pin(z.read(n))!=ex:raise ValueError("artifact package readback "+n)
 for i,p in enumerate(slots):write(p,raw[i*PART:(i+1)*PART])
 rec["artifact_archive_pin"]=pin(raw)
 rec["artifact_members"]=members
 rec["artifact_slots"]=[{"name":p.name,**pin(p.read_bytes())} for p in slots]
 result=json.loads((output/"RESULT.json").read_text())
 rec["candidate_result"]={k:result.get(k) for k in ("status","failure","integrity_failure","source_unchanged","native_forward_calls_observed","successful_native_ticks_observed","failed_partial_native_work_unknown","head_gradient_ascent_updates_written","unique_input_sequences","analytic_work","full_body_optimizer_steps","native_backward_calls")}
 negatives=[json.loads(s) for s in (output/"NEGATIVES.jsonl").read_text().splitlines()]
 return (result["status"]=="CERTIFIED_POSITIVE_FIXED_HEAD" and result["failure"] is None and result["integrity_failure"] is None
  and result["source_unchanged"] is True and result["native_forward_calls_observed"]==12 and result["successful_native_ticks_observed"]==704
  and result["failed_partial_native_work_unknown"] is False and result["head_gradient_ascent_updates_written"]==1
  and result["unique_input_sequences"]==4 and result["full_body_optimizer_steps"]==0 and result["native_backward_calls"]==0
  and len(negatives)==16 and all(x["pass"] for x in negatives)
  and result["analytic_work"]=={"joint_law_evaluations":24,"analytic_gradient_laws":6,"integer_root_brackets":24})
def main():
 work=Path.cwd().resolve()
 source=work/"head_inputs";output=work/"head_actual"
 slots=[work/("HEAD_PART_%03d.bin"%i) for i in range(SLOTS)]
 stdout,stderr=work/"HEAD_CHILD.stdout",work/"HEAD_CHILD.stderr"
 receipt=work/"HEAD_OUTER_RECEIPT.json"
 buildcopy=work/"HEAD_BUILD_RECEIPT.json"
 for p in slots+[stdout,stderr,receipt,buildcopy]:write(p,b"",True)
 rec={"schema":"hepta.native-head-v21.normal-colab-cpu600.owner.v3","status":"STARTED","candidate_start_attempted":False,"candidate_started":False,"candidate_returncode":None,"candidate_timed_out":False,"candidate_timeout_seconds":540,"compiler_calls":0,"provider_calls_inside_candidate":0,"artifact_parts_limit":SLOTS,"artifact_part_bytes":PART,"child_log_acceptance_bytes":MAX_LOG,"inherited_file_hard_limit_bytes":4*1024**2,"runtime_release_status":"external_runtime_receipt_required","errors":[],"input_archive_pin":INPUT_PIN}
 archive=None;child=None;streams=[];good=False;start=time.monotonic()
 try:
  archive=Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])/INPUT_NAME
  stage(archive,source)
  rec["input_before"]={n:pin(filebytes(source/n,16*1024**2)) for n in EXPECTED}
  write(buildcopy,(source/"BUILD_RECEIPT.json").read_bytes())
  sp,bp,rp=(EXPECTED[n] for n in ("source/SOURCE_PINS.json","head_capture","BUILD_RECEIPT.json"))
  command=[sys.executable,"-I","-S","-B",str(source/"source/run_head.py"),"--execute-reviewed-head-menu",
   "--source-root",str(source/"source"),"--source-pins-bytes",str(sp["bytes"]),"--source-pins-sha256",sp["sha256"],
   "--fixtures",str(source/"fixtures"),"--native-binary",str(source/"head_capture"),"--native-binary-bytes",str(bp["bytes"]),"--native-binary-sha256",bp["sha256"],
   "--build-receipt",str(source/"BUILD_RECEIPT.json"),"--build-receipt-bytes",str(rp["bytes"]),"--build-receipt-sha256",rp["sha256"],"--output",str(output)]
  rec["argv"]=command
  dump(receipt,rec)
  out=stdout.open("wb");streams.append(("stdout",out))
  err=stderr.open("wb");streams.append(("stderr",err))
  rec["candidate_start_attempted"]=True
  child=subprocess.Popen(command,cwd=work,stdout=out,stderr=err,start_new_session=True,preexec_fn=limits)
  rec["candidate_started"]=True;rec["child_pid"]=child.pid
  rec["candidate_returncode"]=child.wait(timeout=540)
 except BaseException as e:
  rec["errors"].append(error("stage_or_execute",e))
  rec["candidate_timed_out"]=isinstance(e,subprocess.TimeoutExpired)
 finally:
  if child is not None:
   polled=None
   rec["cleanup_poll_attempted"]=True
   try:
    polled=child.poll();rec["cleanup_poll_returncode"]=polled;rec["cleanup_poll_completed"]=True
   except BaseException as e:rec["errors"].append(error("cleanup_poll",e))
   if polled is None:
    rec["owned_group_kill_attempted"]=True
    try:os.killpg(child.pid,signal.SIGKILL);rec["owned_group_kill_sent"]=True
    except ProcessLookupError:rec["owned_group_absent_at_kill"]=True
    except BaseException as e:rec["errors"].append(error("cleanup_kill",e))
   rec["cleanup_wait_attempted"]=True
   try:
    rec["candidate_returncode"]=child.wait(timeout=20);rec["cleanup_wait_completed"]=True
   except BaseException as e:rec["errors"].append(error("cleanup_wait",e))
  elif rec["candidate_start_attempted"]:
   rec["launch_outcome_unobserved_after_attempt"]=True
  rec["group_quiescence_not_inferred_from_pid_poll"]=True
  for label,stream in streams:
   try:stream.close()
   except BaseException as e:rec["errors"].append(error("child_"+label+"_close",e))
  rec["elapsed_seconds"]=time.monotonic()-start
  try:
   rec["input_after"]={n:pin(filebytes(source/n,16*1024**2)) for n in EXPECTED}
   rec["input_unchanged"]=rec.get("input_before")==rec["input_after"]==EXPECTED
   rec["archive_after"]=pin(filebytes(archive,4*1024**2)) if archive else None
   if not rec["input_unchanged"] or rec["archive_after"]!=INPUT_PIN:raise ValueError("final complete input identity")
  except BaseException as e:rec["errors"].append(error("final_identity",e))
  for label,path in (("stdout",stdout),("stderr",stderr)):
   try:rec[label+"_pin"]=pin(filebytes(path,MAX_LOG))
   except BaseException as e:rec["errors"].append(error("child_log_"+label,e))
  try:good=pack_outputs(output,work,slots,rec)
  except BaseException as e:rec["errors"].append(error("collect_candidate",e))
 rec["passed"]=bool(good and rec["candidate_returncode"]==0 and not rec["errors"])
 rec["status"]="COMPLETE_NATIVE_FIXED_HEAD" if rec["passed"] else "FAILED_OR_INCOMPLETE"
 try:
  raw=(json.dumps(rec,sort_keys=True,indent=2)+"\n").encode()
  if len(raw)>1024**2:raise ValueError("outer final receipt reserve")
  write(receipt,raw)
 except BaseException as e:
  fail={"status":"FINAL_RECEIPT_FAILED","primary_record":rec,"final_receipt_error":error("receipt",e)}
  raw=(json.dumps(fail,sort_keys=True)+"\n").encode()
  if len(raw)>65536:raw=(json.dumps({"status":"FINAL_RECEIPT_FAILED","complete":False,"full_record_pin":pin(raw),"prefix":raw[:8192].decode("utf-8","replace")})+"\n").encode()
  sys.stdout.buffer.write(raw);sys.stdout.flush();return 1
 print(json.dumps({"status":rec["status"],"candidate_returncode":rec["candidate_returncode"],"receipt_pin":pin(raw),"release_status":"external_runtime_receipt_required"}),flush=True)
 return 0 if rec["passed"] else 1
if __name__=="__main__":raise SystemExit(main())
