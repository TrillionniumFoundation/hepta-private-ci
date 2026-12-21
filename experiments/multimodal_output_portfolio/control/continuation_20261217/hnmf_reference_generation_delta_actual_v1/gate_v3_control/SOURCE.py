import os,sys,json,pathlib,hashlib,stat,subprocess,time,traceback,difflib
os.umask(0o077)
spec=json.loads(sys.stdin.read(131073))
task=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-f52-hnmf-generation-delta-v1")
repo=task/"repo";out=task/"gate_v3";module=repo/"MODULE.bazel.lock"
env=dict(os.environ,GIT_NO_LAZY_FETCH="1",GIT_OPTIONAL_LOCKS="0")
assert env.get("CARGO_TARGET_DIR")==str(task/"target_v1")
started=time.monotonic();records=[];normal=False;error=None
module_history=None;module_started=False;final_error=None;post=None
module_current=spec["module_before"]
def pin(p):
 s=p.lstat();assert stat.S_ISREG(s.st_mode) and s.st_nlink==1,str(p)
 h=hashlib.sha256()
 with p.open("rb") as f:
  while True:
   b=f.read(1048576)
   if not b:break
   h.update(b)
 t=p.lstat()
 assert (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns,t.st_ctime_ns)
 return {"path":str(p),"bytes":s.st_size,"sha256":h.hexdigest()}
def check(p,row):
 x=pin(p)
 assert (x["bytes"],x["sha256"])==(row["bytes"],row["sha256"]),str(p)
def embedded(row):
 raw=row["raw_text"].encode("utf-8")
 assert len(raw)==row["bytes"] and hashlib.sha256(raw).hexdigest()==row["sha256"]
 return json.loads(raw)
def git(*args):
 r=subprocess.run(["/usr/bin/git","-C",str(repo),*args],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
 assert r.returncode==0,r.stderr.decode("utf-8","replace")[-4096:]
 return r.stdout
def state(expected_module):
 assert git("rev-parse","HEAD").strip().decode()==spec["base"]
 raw=git("status","--porcelain=v1","-z","--untracked-files=all")
 observed={v[3:].decode() for v in raw.split(b"\0") if v}
 required={x["path"] for x in spec["production"]}|{"qualification/hnmf-reference/Cargo.lock"}
 assert required<=observed and observed<=required|{".audit_tmp/f52-gate-v2/nextest.toml","MODULE.bazel.lock"},observed
 for row in spec["context_pins"]:check(repo/row["path"],row)
 check(repo/".audit_tmp/f52-gate-v2/nextest.toml",spec["config"])
 check(module,expected_module)
 return [pin(repo/x["path"]) for x in spec["production"]]
def module_copy(name):
 source_pin=pin(module);data=module.read_bytes()
 assert len(data)==source_pin["bytes"] and hashlib.sha256(data).hexdigest()==source_pin["sha256"]
 assert pin(module)==source_pin
 destination=out/name
 with destination.open("xb") as f:f.write(data)
 check(destination,source_pin)
 return {"source":source_pin,"saved":pin(destination)}
def module_change():
 before_path=out/"MODULE.before.bazel.lock"
 check(before_path,spec["module_before"])
 after=module_copy("MODULE.after.bazel.lock")
 old=before_path.read_bytes();new=(out/"MODULE.after.bazel.lock").read_bytes()
 lines=difflib.unified_diff(old.decode("utf-8").splitlines(keepends=True),new.decode("utf-8").splitlines(keepends=True),fromfile="a/MODULE.bazel.lock",tofile="b/MODULE.bazel.lock")
 delta="".join(line if line.endswith("\n") else line+"\n\\ No newline at end of file\n" for line in lines)
 delta_path=out/"MODULE.bazel.lock.diff"
 with delta_path.open("xb") as f:f.write(delta.encode("utf-8"))
 return {"before":pin(before_path),"after":after["saved"],"source_after":after["source"],"diff":pin(delta_path),"changed":old!=new}
check(pathlib.Path(spec["stage"]["path"]),spec["stage"])
check(pathlib.Path(spec["stage_terminal"]["path"]),spec["stage_terminal"])
terminal=json.loads(pathlib.Path(spec["stage_terminal"]["path"]).read_text())
assert terminal["job_id"]=="1a29900c748-d253-3f4a" and terminal["exit_code"]==0 and not terminal["cancelled"] and not terminal["timed_out"] and terminal["output_complete"] and terminal["output_durable"]
stage=json.loads(pathlib.Path(spec["stage"]["path"]).read_text())
assert stage["normal"] is True and stage["origin_27_paths_unchanged"] is True
check(pathlib.Path(spec["prior_gate"]["path"]),spec["prior_gate"])
prior=json.loads(pathlib.Path(spec["prior_gate"]["path"]).read_text())
assert prior["normal"] is False and prior["exit_code"]==1 and prior["base"]==spec["base"]
assert [(r["id"],r["exit_code"]) for r in prior["records"]]==[("fmt",0),("check",101)]
assert prior["reference_tests_expected"]==19 and prior["project_deadline_retry_selection_unchanged"] is True
repair=spec["lock_repair"]
check(pathlib.Path(repair["result"]["path"]),repair["result"])
repaired=json.loads(pathlib.Path(repair["result"]["path"]).read_text())
repair_exit=embedded(repair["terminal"]);repair_witness=embedded(repair["witness"])
assert repair_exit["job_id"]==repair["job_id"] and repair_exit["launch_nonce"]==repair["launch_nonce"]
assert repair_exit["exit_code"]==0 and not repair_exit["cancelled"] and not repair_exit["timed_out"]
assert repair_exit["output_complete"] and repair_exit["output_durable"] and repair_exit["terminal_publication_protocol"]==1
assert repair_witness=={"exit_sha256":repair["terminal"]["sha256"],"job_id":repair["job_id"],"launch_nonce":repair["launch_nonce"],"terminal_publication_protocol":1}
assert repaired["normal"] is True and repaired["exit_code"]==0 and repaired["project_tests_executed"]==0
assert repaired["old_packages"]==24 and repaired["new_packages"]==45 and repaired["existing_identities_retained"] is True
assert repaired["removed_identities"]==[] and len(repaired["added_identities"])==21
assert repaired["module_before"]==repaired["module_after"]==spec["module_before"]
lock_pin=next(row for row in spec["context_pins"] if row["path"]=="qualification/hnmf-reference/Cargo.lock")
assert repaired["new_lock"]=={"path":str(repo/lock_pin["path"]),"bytes":lock_pin["bytes"],"sha256":lock_pin["sha256"]}
prior_bazel=spec["prior_bazel_failure"]
check(pathlib.Path(prior_bazel["result"]["path"]),prior_bazel["result"])
failed=json.loads(pathlib.Path(prior_bazel["result"]["path"]).read_text())
failure_terminal=embedded(prior_bazel["terminal"])
assert failure_terminal["job_id"]==prior_bazel["job_id"] and failure_terminal["exit_code"]==1
assert not failure_terminal["cancelled"] and not failure_terminal["timed_out"] and failure_terminal["output_complete"] and failure_terminal["output_durable"]
assert failed["normal"] is False and [(r["id"],r["exit_code"]) for r in failed["records"]]==[("bazel_lock_update",127)]
assert failed["module_history"]["changed"] is False and failed["postimages"]==prior["postimages"]
before=state(module_current)
assert before==prior["postimages"]==prior["records"][0]["postimages"]==prior["records"][1]["postimages"]
for row in spec["production"]:check(repo/row["path"],row)
assert [c["id"] for c in spec["commands"]]==["bazel_lock_update","check","fix","clippy","full_reference_tests","registry_self_test","registry_verify"]
assert spec["commands"][0]["argv"]==["/home/qian-qi/.cargo/bin/just","bazel-lock-update"]
out.mkdir(exist_ok=False)
(out/"INPUT.json").write_text(json.dumps(spec,sort_keys=True),encoding="utf-8")
try:
 module_copy("MODULE.before.bazel.lock")
 check(out/"MODULE.before.bazel.lock",spec["module_before"])
 for command in spec["commands"]:
  name=command["id"];argv=command["argv"]
  assert argv[0] in ("/home/qian-qi/.cargo/bin/just","/home/qian-qi/.cargo/bin/cargo","/usr/bin/python3")
  print(json.dumps({"starting":name,"argv":argv}),flush=True)
  so=out/(name+".stdout.log");se=out/(name+".stderr.log")
  t=time.monotonic()
  if name=="bazel_lock_update":module_started=True
  with so.open("xb") as a,se.open("xb") as b:
   proc=subprocess.run(argv,cwd=repo,env=env,stdin=subprocess.DEVNULL,stdout=a,stderr=b,timeout=max(1,1170-(time.monotonic()-started)))
  rec={"id":name,"argv":argv,"exit_code":proc.returncode,"wall_seconds":time.monotonic()-t,"stdout":pin(so),"stderr":pin(se),"postimages":None,"module":None}
  records.append(rec)
  if name=="bazel_lock_update":
   module_history=module_change();module_current=module_history["source_after"]
  after=state(module_current)
  rec.update(postimages=after,module=pin(module))
  (out/(name+".RECEIPT.json")).write_text(json.dumps(rec,sort_keys=True),encoding="utf-8")
  if name!="fix":assert after==before,"unexpected source change by "+name
  before=after
  print(json.dumps({"completed":name,"exit_code":proc.returncode,"postimages":after}),flush=True)
  if proc.returncode:
   with se.open("rb") as f:f.seek(max(0,se.stat().st_size-8192));tail=f.read(8192).decode("utf-8","replace")
   print(json.dumps({"failed":name,"stderr_tail":tail}),flush=True)
   raise RuntimeError("original command failed: "+name+" exit "+str(proc.returncode))
 normal=True
except Exception as exc:
 error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
finally:
 try:
  if module_started and module_history is None:
   module_history=module_change();module_current=module_history["source_after"]
  post=state(module_current)
 except Exception as exc:
  normal=False;final_error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
 result={"schema":"f52-original-reference-gates-v3","normal":normal,"exit_code":0 if normal else 1,"records":records,"postimages":post,"base":spec["base"],"error":error,"final_validation_error":final_error,"module_history":module_history,"standalone_lock":repaired["new_lock"],"prior_gate":spec["prior_gate"],"lock_repair_result":repair["result"],"wall_seconds":time.monotonic()-started,"production_authority":False,"thetaF":None,"project_deadline_retry_selection_unchanged":True,"reference_tests_expected":19}
 (out/"RESULT.json").write_text(json.dumps(result,sort_keys=True),encoding="utf-8")
 print(json.dumps({"normal":normal,"commands_completed":len(records),"result_path":str(out/"RESULT.json"),"error":error,"final_validation_error":final_error}),flush=True)
raise SystemExit(result["exit_code"])
