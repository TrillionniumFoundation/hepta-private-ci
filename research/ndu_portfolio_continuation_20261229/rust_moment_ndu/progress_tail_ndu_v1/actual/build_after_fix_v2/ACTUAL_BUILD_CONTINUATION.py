import ast,hashlib,json,pathlib,subprocess,sys,shutil,time,traceback
C=pathlib.Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229");B=C/"rust_progress_tail_ndu_candidate_v1";R=B/"repo";O=B/"build_after_fix_v2"
def ident(p):
 b=p.read_bytes();return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
frel="research/ndu_portfolio_continuation_20261229/rust_moment_ndu/progress_tail_ndu_v1/SOURCE_FREEZE_V2.json";fp=R/frel
assert ident(fp)["sha256"]=="c83f28b583e166c15c06148aa7141050a07e82b9ff9772068b3ca66c985acddf"
review=B/"post_fix_review_v1/ROOT_CLIPPY_REVIEW_V1.json";assert ident(review)["sha256"]=="2ab2a337851063e9b5f7bbca0914ec66e3b41feda4fabb7eaf117cdf2244b9d9"
old=json.loads((B/"build_gates_v1/FAILED_BUILD_SUMMARY.json").read_bytes());assert old["tests_passed"]==112 and not old["probe_built"]
target=C/"target-progress-tail-ndu-v1";prior=json.loads((B/"build_gates_v1/TARGET_ADMISSION.json").read_bytes());assert target.is_dir() and prior["path"]==str(target) and not prior["shared_target_reused"]
helper=B/"build_driver_v1/RUN_STAGE.py";assert ident(helper)["sha256"]=="3e49355845d2e130dc45da21dd9dfff465563331cd5f565cb9cd60f3a4109cdb"
O.mkdir(exist_ok=False);shutil.copy2(helper,O/"RUN_STAGE.py")
request={"base":str(B),"gate_directory":"build_after_fix_v2","stage":"progress-tail-probe-build-after-mechanical-fix","freeze":frel,"freeze_sha256":ident(fp)["sha256"],"cargo_target":str(target),"name":"build-probe-after-fix","argv":["/home/qian-qi/.cargo/bin/cargo","build","--locked","-p","codex-hepta-bellman-operator","--example","progress_tail_ndu_probe","-j","3"],"timeout":240,"science":False}
(O/"REQUEST.json").write_text(json.dumps(request,indent=2)+"\n")
record={"schema":"hepta.progress-tail-build-continuation.v2","started_unix":time.time(),"source_freeze":{"path":str(fp),**ident(fp)},"tests_repeated":False,"just_fix_repeated":False,"scientific_execution":False,"tests_passed_before_fix":112,"prior_failed_gate":{"path":str(B/"build_gates_v1/FINAL_GATE_RECEIPT.json"),**ident(B/"build_gates_v1/FINAL_GATE_RECEIPT.json")},"root_clippy_review":{"path":str(review),**ident(review)},"helper":ident(helper),"target_reuse_scope":"Only this same isolated macro candidate target after the approved single mechanical Clippy edit; no other candidate cache.","requested_stage_seconds":240}
ok=False
try:
 t=time.monotonic();x=subprocess.run(["/usr/bin/python3","-I","-S",str(O/"RUN_STAGE.py")],input=json.dumps(request).encode(),capture_output=True,timeout=285)
 (O/"outer.stdout.log").write_bytes(x.stdout);(O/"outer.stderr.log").write_bytes(x.stderr)
 receipt=O/"build-probe-after-fix.receipt.json";r=json.loads(receipt.read_bytes())
 record.update(wrapper_exit_code=x.returncode,child_exit_code=r["exit_code"],source_changed=r["source_changed"],elapsed_seconds=time.monotonic()-t,build_receipt={"path":str(receipt),**ident(receipt)})
 assert x.returncode==0 and r["exit_code"]==0 and not r["source_changed"]
 original=target/"debug/examples/progress_tail_ndu_probe";ret=O/"retained_binary";ret.mkdir();native=ret/original.name;shutil.copy2(original,native);assert ident(original)==ident(native)
 record["retained_binary"]={"path":str(native),**ident(native)};record["source_files"]=151;ok=True
except BaseException as e:
 record.update(error_type=type(e).__name__,error=str(e));(O/"exception.txt").write_text(traceback.format_exc())
finally:
 record["passed"]=ok;record["finished_unix"]=time.time();(O/"FINAL_BUILD_CONTINUATION_RECEIPT.json").write_text(json.dumps(record,indent=2)+"\n")
 print(json.dumps(record),flush=True)
if not ok:raise SystemExit(1)
