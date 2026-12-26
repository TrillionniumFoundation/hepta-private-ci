import pathlib,json,hashlib,os,subprocess,time,traceback,sys
root=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-native-weighted-law-20261226-v1")
work=root/"projection_v1";evidence=root/"build_v3_fixture_corrected";evidence.mkdir(exist_ok=False)
raw=sys.stdin.buffer.read();inp=json.loads(raw)
def write(path,data):
 with path.open("xb") as f:
  if f.write(data)!=len(data):raise OSError("short write")
  f.flush();os.fsync(f.fileno())
 if path.read_bytes()!=data:raise OSError("readback mismatch")
def jsave(name,obj):write(evidence/name,(json.dumps(obj,indent=2,sort_keys=True)+"\n").encode())
write(evidence/"INPUT.original.json",raw)
record={"schema":"ndu.native-weighted-law.minimal-build.v3","status":"FAILED","previous_failures_preserved":["build_v1","build_v2_dependency_complete"],"commands":[]}
status=1
try:
 before=json.loads((root/"build_v2_dependency_complete/RESULT.json").read_bytes())["source_after"]
 for rel,m in before.items():
  b=(work/rel).read_bytes();assert len(b)==m["bytes"] and hashlib.sha256(b).hexdigest()==m["sha256"],rel
 path=work/"codex-rs/weighted-law-check/src/weighted_conditional_moments_tests.rs"
 previous=path.read_bytes();assert hashlib.sha256(previous).hexdigest()==inp["original_sha256"]
 write(evidence/"TESTS_BEFORE.original.rs",previous)
 new=inp["new_test_source"].encode()
 assert hashlib.sha256(new).hexdigest()==inp["new_sha256"]
 assert previous.decode().replace(inp["before"],inp["after"])==new.decode()
 pending=path.with_name(path.name+".pending_v3");write(pending,new);os.replace(pending,path)
 for name,argv in [("fmt",["/home/qian-qi/.cargo/bin/just","fmt"]),("test",["/home/qian-qi/.cargo/bin/just","test","--offline","-p","codex-hepta-ndu-weighted-law-check","--success-output","immediate"])]:
  jsave(name+".REQUEST.json",{"argv":argv,"cwd":str(work),"timeout":120})
  print("START "+name,flush=True);start=time.monotonic()
  with (evidence/(name+".stdout")).open("xb") as so,(evidence/(name+".stderr")).open("xb") as se:
   run=subprocess.run(argv,cwd=work,stdout=so,stderr=se,timeout=120)
   for f in [so,se]:f.flush();os.fsync(f.fileno())
  ret={"name":name,"exit":run.returncode,"wall_seconds":time.monotonic()-start}
  for ext in [".stdout",".stderr"]:
   b=(evidence/(name+ext)).read_bytes();ret[name+ext]={"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
  jsave(name+".RETURN.json",ret);record["commands"].append(ret);print(json.dumps(ret),flush=True)
  if run.returncode:raise RuntimeError(name+" failed")
 log=(evidence/"test.stderr").read_text()
 assert "25 tests run: 25 passed, 0 skipped" in log
 record["tests"]={"new":8,"unchanged_original":17,"passed":25,"failed":0,"skipped":0}
 record["status"]="PASSED";status=0
except BaseException as e:record["error"]={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
finally:
 record["source_after"]={}
 for rel in json.loads((root/"build_v2_dependency_complete/RESULT.json").read_bytes())["source_after"]:
  p=work/rel
  if p.is_file():
   b=p.read_bytes();record["source_after"][rel]={"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
 jsave("RESULT.json",record)
 print(json.dumps({"status":record["status"],"tests":record.get("tests"),"error":record.get("error"),"evidence":str(evidence)}),flush=True)
sys.exit(status)
