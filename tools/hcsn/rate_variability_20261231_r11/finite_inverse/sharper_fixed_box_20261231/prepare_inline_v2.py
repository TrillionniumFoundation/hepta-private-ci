import hashlib,json,os,pathlib,resource,runpy,sys,time,traceback
began=time.perf_counter()
d=json.loads(sys.stdin.read())
root=pathlib.Path(d["work"])
root.mkdir(exist_ok=False)
receipt={"status":"started","source_progress":[],"input_progress":[],"runner_entered":False,"one_process":True,"new_ODE_solves":0}
code=1
try:
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
 resource.setrlimit(resource.RLIMIT_CPU,(20,25))
 resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216))
 receipt["resources"]={"affinity":sorted(os.sched_getaffinity(0)),"as":list(resource.getrlimit(resource.RLIMIT_AS)),"cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),"file":list(resource.getrlimit(resource.RLIMIT_FSIZE))}
 for name,text in d["files"].items():
  row={"name":name,"status":"started"};receipt["source_progress"].append(row)
  raw=text.encode();actual=hashlib.sha256(raw).hexdigest();row["actual_sha256"]=actual
  if actual!=d["hashes"][name]:raise ValueError("Source SHA mismatch: "+name)
  p=root/name;p.write_bytes(raw)
  if p.read_bytes()!=raw:raise ValueError("Source readback mismatch: "+name)
  row.update(status="completed",bytes=len(raw))
 for item in d["inputs"]:
  row={"name":item["to"],"status":"started"};receipt["input_progress"].append(row)
  raw=item["text"].encode();actual=hashlib.sha256(raw).hexdigest();row["actual_sha256"]=actual
  if actual!=item["sha256"]:raise ValueError("Input SHA mismatch: "+item["to"])
  p=root/item["to"];p.write_bytes(raw)
  if p.read_bytes()!=raw:raise ValueError("Input readback mismatch: "+item["to"])
  row.update(status="completed",bytes=len(raw))
 (root/"output").mkdir()
 config=root/"CONFIG.json";config.write_text(json.dumps(d["config"],indent=2)+"\n")
 sys.argv=[str(root/"saved_arithmetic_runner.py"),"--config",str(config)]
 receipt["runner_entered"]=True
 try:
  runpy.run_path(sys.argv[0],run_name="__main__");code=0
 except SystemExit as e:
  code=e.code if isinstance(e.code,int) else (0 if e.code is None else 1)
 receipt["status"]="completed" if code==0 else "runner_failed"
except BaseException as e:
 receipt.update(status="preparation_or_execution_failed",error={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()})
finally:
 receipt["exit_code"]=code
 receipt["source_preparation_and_execution_seconds"]=time.perf_counter()-began
 (root/"BOOTSTRAP_RECEIPT.json").write_text(json.dumps(receipt,indent=2)+"\n")
print(json.dumps({"preparation_status":receipt["status"],"exit_code":code}))
raise SystemExit(code)
