import hashlib,json,os,pathlib,re,signal,subprocess,sys,time,traceback,zipfile
root=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-native-law-sensitivity-20261226-v1")
work=root/"candidate"/"validation"
out=root/"first_native_validation_q2_cwd_repaired";out.mkdir(exist_ok=False)
manifest_path=root/"SOURCE_MANIFEST.json"
expected_manifest="bf4f6ea97b1251afa5084196bd13a24d9e40783f900723cac1e67498aacf3f3f"
def sha(b):return hashlib.sha256(b).hexdigest()
def put(path,data):
 if isinstance(data,str):data=data.encode()
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb") as f:
  view=memoryview(data)
  while view:
   n=f.write(view)
   if not n:raise OSError("zero write")
   view=view[n:]
  f.flush();os.fsync(f.fileno())
 if path.read_bytes()!=data:raise OSError("write readback mismatch")
 return {"bytes":len(data),"sha256":sha(data)}
def save(name,obj):return put(out/name,json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2)+"\n")
def file_record(path):b=path.read_bytes();return {"bytes":len(b),"sha256":sha(b)}
started=time.monotonic()
record={"schema":"hepta.ndu.native-sensitivity.actual-validation.v2","preserved_previous_failure":"first_native_validation_q1","status":"FAILED","new_tests_planned":10,"old_25_tests_execution":0,"automatic_retries":0,"source_manifest_sha256":expected_manifest,"commands":[],"scope":"isolated numeric Rust closure; not full workspace CI, no model/bank/consumer/ref changes"}
error=None;code=1
try:
 mb=manifest_path.read_bytes()
 if sha(mb)!=expected_manifest:raise ValueError("source manifest mismatch")
 mf=json.loads(mb)
 for rel,entry in mf["files"].items():
  p=root/"candidate"/rel;b=p.read_bytes()
  if len(b)!=entry["bytes"] or sha(b)!=entry["sha256"]:raise ValueError("source before: "+rel)
  put(out/"source"/rel,b)
 put(out/"SOURCE_MANIFEST.original.json",mb)
 save("ADMISSION.json",{"source_members":len(mf["files"]),"cwd":str(work),"absolute_close_tolerance":2e-12,"max_elapsed_command_seconds":120,"normal_timeout_seconds":150,"env_keys":["PATH","CARGO_NET_OFFLINE","CARGO_BUILD_JOBS","NEXTEST_PROFILE","RUST_MIN_STACK"],"old_tests_filtered":True,"all_result_debug_written_before_assert":True,"planned_output_bytes":16777216,"python":sys.version,"executable":sys.executable})
 commands=[
  ("compile",["/home/qian-qi/.cargo/bin/cargo","test","--offline","-p","codex-hepta-ndu-finite-law-sensitivity-check","--lib","--no-run"],work/"codex-rs"),
  ("test",["/home/qian-qi/.cargo/bin/just","test","--offline","-p","codex-hepta-ndu-finite-law-sensitivity-check","-E","test(finite_law_sensitivity::tests::)","--success-output","immediate"],work),
 ]
 for name,argv,command_cwd in commands:
  remaining=120-(time.monotonic()-started)
  if remaining<=0:raise TimeoutError("command admission deadline")
  save(name+".REQUEST.json",{"argv":argv,"cwd":str(command_cwd),"timeout_remaining_seconds":remaining,"role":name,"no_numerical_retry":True})
  start=time.monotonic()
  timeout=False;command_error=None;returncode=None
  try:
   with (out/(name+".stdout")).open("xb") as so,(out/(name+".stderr")).open("xb") as se:
    try:
     child=subprocess.Popen(argv,cwd=command_cwd,stdout=so,stderr=se,start_new_session=True)
     try:
      returncode=child.wait(timeout=remaining)
     except subprocess.TimeoutExpired:
      os.killpg(child.pid,signal.SIGKILL)
      returncode=child.wait()
      raise
    finally:
     so.flush();os.fsync(so.fileno());se.flush();os.fsync(se.fileno())
  except BaseException as e:
   command_error={"type":type(e).__name__,"message":str(e)}
   timeout=isinstance(e,subprocess.TimeoutExpired)
  ret={"name":name,"returncode":returncode,"timeout":timeout,"error":command_error,"wall_seconds":time.monotonic()-start,"stdout":file_record(out/(name+".stdout")),"stderr":file_record(out/(name+".stderr"))}
  save(name+".RETURN.json",ret);record["commands"].append(ret)
  print(json.dumps(ret),flush=True)
  if sum(p.stat().st_size for p in out.rglob("*") if p.is_file())>16777216:raise RuntimeError("retained output bytes above frozen cap")
  if command_error is not None or returncode!=0:raise RuntimeError(name+" failed; original returns retained")
 # Success requires real nextest output, exact test membership and complete returns.
 text=(out/"test.stderr").read_text()+(out/"test.stdout").read_text()
 expected=json.loads((root/"candidate"/"VALIDATION_PLAN.json").read_text())["tests"]
 passed=re.findall(r"PASS\s+\[\s*[0-9.]+s\]\s+\S+\s+finite_law_sensitivity::tests::([a-z0-9_]+)",text)
 # Keep the raw logs authoritative; do not infer a PASS from produced numbers.
 if sorted(passed)!=sorted(expected):raise AssertionError("actual PASS names do not match ten frozen derivative tests: "+repr(passed))
 if not re.search(r"10 tests run: 10 passed",text):raise AssertionError("missing actual ten-pass summary")
 returns=[line for line in text.splitlines() if line.startswith("COMPLETE_RETURN ")]
 save("RETURN_INDEX.json",{"count":len(returns),"returns":[{"index":i,"utf8_bytes":len(s.encode()),"sha256":sha(s.encode()),"text":s} for i,s in enumerate(returns)]})
 if len(returns)!=59:raise AssertionError("expected complete fixed 59 API returns, got "+str(len(returns)))
 source_after={}
 for rel,entry in mf["files"].items():
  b=(root/"candidate"/rel).read_bytes()
  source_after[rel]={"bytes":len(b),"sha256":sha(b),"equal_to_frozen":len(b)==entry["bytes"] and sha(b)==entry["sha256"]}
 save("SOURCE_AFTER.json",source_after)
 if not all(v["equal_to_frozen"] for v in source_after.values()):raise AssertionError("frozen source changed during compilation")
 record.update(status="PASSED",new_tests_passed=10,passed_names=passed,complete_api_return_records=len(returns),expected_refusals=12,source_after_all_equal=True,maximum_close_tolerance=2e-12,total_wall_seconds=time.monotonic()-started)
 code=0
except BaseException as exc:
 error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
 save("FAILURE.json",error)
finally:
 record["error"]=error;record["exit_code"]=code
 save("RESULT.json",record)
 save("PROCESS.json",{"status":record["status"],"exit_code":code,"error":error,"old_tests_execution":0,"automatic_retry":False})
 files=[p for p in sorted(out.rglob("*")) if p.is_file()]
 fmanifest={str(p.relative_to(out)):file_record(p) for p in files}
 save("FILE_MANIFEST.json",{"files":fmanifest})
 zpath=root/"first_native_validation_q2_cwd_repaired.original.zip"
 with zipfile.ZipFile(zpath,"x",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for p in files+[out/"FILE_MANIFEST.json"]:z.write(p,str(p.relative_to(out)))
 with zipfile.ZipFile(zpath) as z:
  bad=z.testzip()
  if bad:raise RuntimeError("CRC "+bad)
  for rel,entry in fmanifest.items():
   b=z.read(rel)
   if len(b)!=entry["bytes"] or sha(b)!=entry["sha256"]:raise RuntimeError("archive member mismatch "+rel)
 handoff={"status":record["status"],"exit_code":code,"result":str(out/"RESULT.json"),"result_identity":file_record(out/"RESULT.json"),"archive":{"path":str(zpath),**file_record(zpath)},"source_manifest_sha256":expected_manifest,"new_tests_passed":record.get("new_tests_passed"),"old_tests_execution":0,"error":error}
 save("HANDOFF.json",handoff)
 print(json.dumps(handoff),flush=True)
sys.exit(code)
