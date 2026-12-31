import hashlib,json,os,pathlib,re,subprocess,sys,time
base=pathlib.Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/rust_macro_stochastic_integration_candidate_v1")
repo=base/"repo";driver=base/"gate_driver_v1";out=base/"integration_gates_v1"
assert not out.exists();out.mkdir()
freeze_path=base/"INTEGRATION_SOURCE_FREEZE_V1.json"
def ident(p):
 b=p.read_bytes();return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
assert ident(freeze_path)["sha256"]=="85116e5f3354cd80bf8092d27424a1ad3d4e02f46527f6f1ecc0022255fdc0b9"
freeze=json.loads(freeze_path.read_text())
def inputs():return {k:ident(repo/k) for k in freeze["files"]}
expected={k:{x:v[x] for x in ("bytes","sha256")} for k,v in freeze["files"].items()}
assert len(expected)==172 and inputs()==expected
target=base.parent/"target-macro-stochastic-integration-v1"
assert not target.exists();target.mkdir()
stat=os.statvfs(target);free=stat.f_bavail*stat.f_frsize
meminfo=pathlib.Path("/proc/meminfo").read_text()
available_kib=int(next(line.split()[1] for line in meminfo.splitlines() if line.startswith("MemAvailable:")))
admission={"target":str(target),"previously_absent":True,"disk_available_bytes":free,"memory_available_kib":available_kib,"outer_cgroup_membership":pathlib.Path("/proc/self/cgroup").read_text(),"loadavg":pathlib.Path("/proc/loadavg").read_text(),"requested_cpu_quota_percent":300,"requested_memory_max_bytes":17179869184}
(out/"TARGET_ADMISSION.json").write_text(json.dumps(admission,indent=2,sort_keys=True)+"\n")
assert free>2147483648 and available_kib>8388608
helper=driver/"RUN_STAGE.py"
helper_identity=json.loads((driver/"DRIVER_FREEZE.json").read_text())["run_stage"]
assert ident(helper)=={k:helper_identity[k] for k in ("bytes","sha256")}
stages=[];started=time.monotonic();error=None;test_count=None
try:
 for name,argv,timeout in [
 ("just-test",["/home/qian-qi/.cargo/bin/just","test","--locked","-p","codex-hepta-bellman-operator"],600),
 ("just-fix",["/home/qian-qi/.cargo/bin/just","fix","-p","codex-hepta-bellman-operator"],300)]:
  request={"base":str(base),"gate_directory":"integration_gates_v1","freeze":"../INTEGRATION_SOURCE_FREEZE_V1.json","freeze_sha256":ident(freeze_path)["sha256"],"name":name,"argv":argv,"timeout":timeout,"cargo_target":str(target),"science":False}
  (out/(name+".request.json")).write_text(json.dumps(request,indent=2,sort_keys=True)+"\n")
  with (out/(name+"-wrapper.stdout.log")).open("xb") as so,(out/(name+"-wrapper.stderr.log")).open("xb") as se:
   p=subprocess.run(["/usr/bin/python3","-I","-S",str(helper)],input=json.dumps(request).encode(),stdout=so,stderr=se,timeout=timeout+30)
  receipt_path=out/(name+".receipt.json")
  item={"name":name,"wrapper_exit_code":p.returncode,"receipt":ident(receipt_path) if receipt_path.exists() else None}
  stages.append(item)
  assert p.returncode==0,("stage_failed",item)
  receipt=json.loads(receipt_path.read_text())
  assert receipt["exit_code"]==0 and not receipt["source_changed"] and receipt["owned_group_cleanup"]["performed_before_artifact_reads"]
  if name=="just-test":
   text=(out/"just-test.stdout.log").read_text(errors="replace")+(out/"just-test.stderr.log").read_text(errors="replace")
   matches=re.findall(r"(\d+) tests run:\s+(\d+) passed,\s+(\d+) skipped",text)
   assert matches, "nextest summary missing"
   test_count={"run":int(matches[-1][0]),"passed":int(matches[-1][1]),"skipped":int(matches[-1][2])}
   assert test_count=={"run":117,"passed":117,"skipped":0},test_count
except BaseException as exc:
 error={"type":type(exc).__name__,"message":str(exc)}
after=inputs()
result={"schema":"hepta.macro-stochastic-first-integration-gates.v1","all_passed":error is None and after==expected,"source_freeze":ident(freeze_path),"source_count":len(expected),"sources_unchanged":after==expected,"test_count":test_count,"stages":stages,"elapsed_seconds":time.monotonic()-started,"error":error,"scientific_qualification_executions":0,"native_qualification_executions":0,"tests_repeated_after_fix":False,"target":str(target)}
receipt=out/"FINAL_INTEGRATION_GATE_RECEIPT.json";receipt.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
print(json.dumps(result|{"receipt":{"path":str(receipt),**ident(receipt)}},sort_keys=True))
sys.exit(0 if result["all_passed"] else 1)
