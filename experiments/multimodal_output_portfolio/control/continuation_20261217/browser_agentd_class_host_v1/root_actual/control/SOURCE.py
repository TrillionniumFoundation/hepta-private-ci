import os,sys,json,pathlib,stat,hashlib,subprocess,time,traceback
os.umask(0o077)
spec=json.loads(sys.stdin.read(131073))
task=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-f53-browser-class-host-v1")
repo=task/"repo";out=task/"gate_v1"
env=dict(os.environ,GIT_NO_LAZY_FETCH="1",GIT_OPTIONAL_LOCKS="0")
started=time.monotonic();records=[];normal=False;error=None;post=None;final_error=None
def pin(p):
 s=p.lstat();assert stat.S_ISREG(s.st_mode) and s.st_nlink==1,str(p)
 data=p.read_bytes();t=p.lstat()
 assert (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns,t.st_ctime_ns)
 return {"path":str(p),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
def check(p,row):
 x=pin(p);assert (x["bytes"],x["sha256"])==(row["bytes"],row["sha256"]),str(p)
def git(*args):
 r=subprocess.run(["/usr/bin/git","-C",str(repo),*args],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120)
 assert r.returncode==0,r.stderr.decode("utf-8","replace")[-4096:]
 return r.stdout
def state():
 assert git("rev-parse","HEAD").strip().decode()==spec["base"]
 status=git("status","--porcelain=v1","-z","--untracked-files=all")
 assert {r[3:].decode() for r in status.split(b"\0") if r}=={r["path"] for r in spec["production"]}
 for r in spec["context_pins"]:check(repo/r["path"],r)
 return [pin(repo/r["path"]) for r in spec["production"]]
for row in (spec["stage"],spec["terminal"],spec["witness"]):check(pathlib.Path(row["path"]),row)
stage=json.loads(pathlib.Path(spec["stage"]["path"]).read_text())
terminal=json.loads(pathlib.Path(spec["terminal"]["path"]).read_text())
witness=json.loads(pathlib.Path(spec["witness"]["path"]).read_text())
assert stage["normal"] is True and stage["origin_27_paths_unchanged"] is True and stage["base"]==spec["base"]
assert terminal["job_id"]==spec["stage_job"] and terminal["exit_code"]==0 and not terminal["cancelled"] and not terminal["timed_out"]
assert terminal["output_complete"] and terminal["output_durable"] and terminal["terminal_publication_protocol"]==1
assert witness=={"exit_sha256":spec["terminal"]["sha256"],"job_id":spec["stage_job"],"launch_nonce":terminal["launch_nonce"],"terminal_publication_protocol":1}
for r in spec["production"]:check(repo/r["path"],r)
before=state()
assert spec["commands"]==[{"id":"fmt","argv":["/home/qian-qi/.cargo/bin/just","fmt"],"cwd_relative":"codex-rs"},{"id":"browser_package_tests","argv":["/usr/bin/npm","test"],"cwd_relative":"apps/hepta-browser"}]
out.mkdir(exist_ok=False)
(out/"INPUT.json").write_text(json.dumps(spec,sort_keys=True),encoding="utf-8")
try:
 for command in spec["commands"]:
  name=command["id"];so=out/(name+".stdout.log");se=out/(name+".stderr.log")
  print(json.dumps({"starting":name,"argv":command["argv"]}),flush=True);t=time.monotonic()
  with so.open("xb") as a,se.open("xb") as b:
   r=subprocess.run(command["argv"],cwd=repo/command["cwd_relative"],env=env,stdin=subprocess.DEVNULL,stdout=a,stderr=b,timeout=max(1,540-(time.monotonic()-started)))
  after=state()
  record={"id":name,"argv":command["argv"],"cwd":str(repo/command["cwd_relative"]),"exit_code":r.returncode,"wall_seconds":time.monotonic()-t,"stdout":pin(so),"stderr":pin(se),"postimages":after}
  records.append(record)
  (out/(name+".RECEIPT.json")).write_text(json.dumps(record,sort_keys=True),encoding="utf-8")
  if name!="fmt":assert after==before,"project test rewrote sources"
  before=after
  print(json.dumps({"completed":name,"exit_code":r.returncode,"postimages":after}),flush=True)
  if r.returncode:raise RuntimeError("original command failed: "+name+" exit "+str(r.returncode))
 normal=True
except Exception as exc:
 error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
finally:
 try:post=state()
 except Exception as exc:normal=False;final_error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
 result={"schema":"f53-original-browser-package-gates-v1","normal":normal,"exit_code":0 if normal else 1,"base":spec["base"],"records":records,"postimages":post,"error":error,"final_validation_error":final_error,"wall_seconds":time.monotonic()-started,"original_project_test_settings_unchanged":True,"stage":spec["stage"],"actual_package_test_count":"read original complete npm stdout","production_deployed":False}
 (out/"RESULT.json").write_text(json.dumps(result,sort_keys=True),encoding="utf-8")
 print(json.dumps({"normal":normal,"commands":len(records),"result_path":str(out/"RESULT.json"),"error":error,"final_validation_error":final_error}),flush=True)
raise SystemExit(result["exit_code"])
