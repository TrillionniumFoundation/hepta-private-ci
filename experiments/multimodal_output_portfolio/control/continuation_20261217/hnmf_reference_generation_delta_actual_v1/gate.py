import os,sys,json,pathlib,hashlib,stat,subprocess,time,traceback
os.umask(0o077)
spec=json.loads(sys.stdin.read(131073))
task=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-f52-hnmf-generation-delta-v1")
repo=task/"repo";out=task/"gate_v1"
env=dict(os.environ,GIT_NO_LAZY_FETCH="1",GIT_OPTIONAL_LOCKS="0")
assert env.get("CARGO_TARGET_DIR")==str(task/"target_v1")
started=time.monotonic();records=[];normal=False;error=None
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
def git(*args):
 r=subprocess.run(["/usr/bin/git","-C",str(repo),*args],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
 assert r.returncode==0,r.stderr.decode("utf-8","replace")[-4096:]
 return r.stdout
def state():
 assert git("rev-parse","HEAD").strip().decode()==spec["base"]
 raw=git("status","--porcelain=v1","-z","--untracked-files=all")
 observed={v[3:].decode() for v in raw.split(b"\0") if v}
 required={x["path"] for x in spec["production"]}
 assert required<=observed and observed<=required|{".audit_tmp/f52-gate-v2/nextest.toml"},observed
 for row in spec["context_pins"]:check(repo/row["path"],row)
 check(repo/".audit_tmp/f52-gate-v2/nextest.toml",spec["config"])
 return [pin(repo/x["path"]) for x in spec["production"]]
check(pathlib.Path(spec["stage"]["path"]),spec["stage"])
check(pathlib.Path(spec["stage_terminal"]["path"]),spec["stage_terminal"])
terminal=json.loads(pathlib.Path(spec["stage_terminal"]["path"]).read_text())
assert terminal["job_id"]=="1a29900c748-d253-3f4a" and terminal["exit_code"]==0 and not terminal["cancelled"] and not terminal["timed_out"] and terminal["output_complete"] and terminal["output_durable"]
stage=json.loads(pathlib.Path(spec["stage"]["path"]).read_text())
assert stage["normal"] is True and stage["origin_27_paths_unchanged"] is True
before=state()
for row in spec["production"]:check(repo/row["path"],row)
out.mkdir(exist_ok=False)
(out/"INPUT.json").write_text(json.dumps(spec,sort_keys=True),encoding="utf-8")
try:
 for command in spec["commands"]:
  name=command["id"];argv=command["argv"]
  assert name in ("fmt","check","fix","clippy","full_reference_tests","registry_self_test","registry_verify")
  assert argv[0] in ("/home/qian-qi/.cargo/bin/just","/home/qian-qi/.cargo/bin/cargo","/usr/bin/python3")
  print(json.dumps({"starting":name,"argv":argv}),flush=True)
  so=out/(name+".stdout.log");se=out/(name+".stderr.log")
  t=time.monotonic()
  with so.open("xb") as a,se.open("xb") as b:
   proc=subprocess.run(argv,cwd=repo,env=env,stdin=subprocess.DEVNULL,stdout=a,stderr=b,timeout=max(1,1170-(time.monotonic()-started)))
  after=state()
  rec={"id":name,"argv":argv,"exit_code":proc.returncode,"wall_seconds":time.monotonic()-t,"stdout":pin(so),"stderr":pin(se),"postimages":after}
  records.append(rec)
  (out/(name+".RECEIPT.json")).write_text(json.dumps(rec,sort_keys=True),encoding="utf-8")
  if name not in ("fmt","fix"):assert after==before,"unexpected source change by "+name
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
 post=state()
 result={"schema":"f52-original-reference-gates-v1","normal":normal,"exit_code":0 if normal else 1,"records":records,"postimages":post,"base":spec["base"],"error":error,"wall_seconds":time.monotonic()-started,"production_authority":False,"thetaF":None,"project_deadline_retry_selection_unchanged":True,"reference_tests_expected":19}
 (out/"RESULT.json").write_text(json.dumps(result,sort_keys=True),encoding="utf-8")
 print(json.dumps({"normal":normal,"commands_completed":len(records),"result_path":str(out/"RESULT.json"),"error":error}),flush=True)
raise SystemExit(result["exit_code"])
