import os,sys,pathlib,json,hashlib,stat,subprocess,time,traceback
os.umask(0o077)
spec=json.loads(sys.stdin.read(65537))
task=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/f44-threadstore-initialization-lifecycle-v1")
repo=task/"repo";work=repo/"codex-rs"
out=task/"f49_native_dependency_build_v8";out.mkdir(exist_ok=False)
env=dict(os.environ,GIT_NO_LAZY_FETCH="1",GIT_OPTIONAL_LOCKS="0")
started=time.monotonic();records=[];artifacts={};normal=False;error=None;recovery_observation=None

def pin_file(p,executable=False):
 s=p.lstat();assert stat.S_ISREG(s.st_mode),str(p)
 if executable:assert s.st_mode & 0o111,str(p)
 h=hashlib.sha256();size=0
 with p.open("rb") as f:
  while True:
   b=f.read(1024*1024)
   if not b:break
   size+=len(b);h.update(b)
 assert size==s.st_size
 return {"path":str(p),"bytes":size,"sha256":h.hexdigest(),"mode":oct(stat.S_IMODE(s.st_mode))}

def source_gate():
 h=subprocess.run(["/usr/bin/git","-C",str(repo),"rev-parse","HEAD"],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
 assert h.returncode==0 and h.stdout.strip()==b"9b849ab60cb26677831b3fcac409317093e9585e"
 ml=pin_file(repo/"MODULE.bazel.lock");assert (ml["bytes"],ml["sha256"])==(spec["module_lock"]["bytes"],spec["module_lock"]["sha256"])
 r=subprocess.run(["/usr/bin/git","-C",str(repo),"status","--porcelain=v1","-z","--untracked-files=all"],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120)
 assert r.returncode==0
 rows=[x.decode() for x in r.stdout.split(b"\0") if x]
 assert {x[3:] for x in rows}=={x["path"] for x in spec["pins"]},"source status"
 for row in spec["pins"]:
  a=pin_file(repo/row["path"]);assert a["bytes"]==row["bytes"] and a["sha256"]==row["sha256"],row["path"]
 return rows

def recovery_gate():
 recovery=spec["recovery"]
 assert recovery["job_id"]=="1a29912151a-d253-4094"
 previous=pathlib.Path("/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs")/recovery["job_id"]/"exit.json"
 a=pin_file(previous)
 assert (a["bytes"],a["sha256"])==(recovery["exit"]["bytes"],recovery["exit"]["sha256"])
 terminal=json.loads(previous.read_text())
 assert terminal["job_id"]==recovery["job_id"] and terminal["launch_nonce"]==recovery["launch_nonce"] and terminal["terminal_publication_protocol"]==1
 assert terminal["exit_code"]==-15 and terminal["cancelled"] is True and terminal["timed_out"] is False
 assert terminal["output_complete"] is True and terminal["output_durable"] is True
 for stream in ("stdout","stderr"):
  count=recovery["logs"][stream]["bytes"]
  assert terminal["log_bytes"][stream]=={"seen":count,"stored":count}
  assert terminal["log_errors"][stream] is None and terminal["log_synced"][stream] is True and terminal["log_truncated"][stream] is False
 observed={}
 for name,path in (("v6_result",task/"f49_native_dependency_build_v6"/"RESULT.json"),("v6_target",task/"f49_native_build_cache_v6"),("v6_zsh",task/"f49_native_build_cache_v6"/"debug"/"codex-execve-wrapper")):
  try:s=path.lstat()
  except FileNotFoundError:observed[name]={"path":str(path),"present":False};continue
  item={"path":str(path),"present":True,"bytes":s.st_size,"mode":oct(stat.S_IMODE(s.st_mode)),"regular":stat.S_ISREG(s.st_mode),"symlink":stat.S_ISLNK(s.st_mode)}
  if name=="v6_result" and item["regular"] and s.st_size<=8388608:item["pin"]=pin_file(path)
  observed[name]=item
 report={"schema":"f49-native-build-recovery-preflight-v8","old_exit":a,"old_terminal":terminal,"observed_paths":observed,"cancellation_cause":None,"descendant_quiescence_asserted":False,"old_artifacts_admitted":False}
 with (out/"RECOVERY_PREFLIGHT.json").open("x") as f:json.dump(report,f,sort_keys=True)
 print(json.dumps(report),flush=True)
 assert not observed["v6_result"]["present"],"V6 RESULT exists; preserve and review before new build"
 assert not observed["v6_target"]["present"] and not observed["v6_zsh"]["present"],"old private target reappeared; preserve and review before fresh build"
 return report

try:
 target=task/"f49_native_build_cache_v8"
 assert os.environ["CARGO_TARGET_DIR"]==str(target) and not target.exists() and not target.is_symlink(),"exclusive task target"
 disk=os.statvfs(task);available=disk.f_bavail*disk.f_frsize
 print(json.dumps({"build_target":str(target),"free_bytes_before":available,"minimum_free_bytes":137438953472,"previous_shared_artifacts_missing_before_test":True,"previous_failed_preflight_job":"1a298a2782a-d253-37f6","test_cases_executed_by_that_job":0}),flush=True)
 assert available>=137438953472,"insufficient free space for bounded complete Rust build"
 recovery_observation=recovery_gate()
 previous=pathlib.Path("/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs")/spec["prior_terminal"]["job_id"]/"exit.json"
 p=pin_file(previous);assert (p["bytes"],p["sha256"])==(spec["prior_terminal"]["bytes"],spec["prior_terminal"]["sha256"])
 terminal=json.loads(previous.read_text())
 assert terminal["job_id"]==spec["prior_terminal"]["job_id"] and terminal["exit_code"]==0 and terminal["output_complete"] is True and terminal["output_durable"] is True and terminal["cancelled"] is False and terminal["timed_out"] is False
 diagnostic=spec["source_read_diagnostic"]
 for role in ("failed_result","failed_terminal","diagnostic_terminal","diagnostic_stdout"):
  pin=diagnostic[role];actual=pin_file(pathlib.Path(pin["path"]))
  assert (actual["bytes"],actual["sha256"])==(pin["bytes"],pin["sha256"]),role
 failed=json.loads(pathlib.Path(diagnostic["failed_result"]["path"]).read_text())
 assert failed["normal"] is False and failed["exit"]==1 and failed["records"]==[] and failed["artifacts"]=={} and failed["test_suite_executed"] is False
 assert failed["error"]["type"]=="TimeoutExpired" and "'status'" in failed["error"]["message"] and "30 seconds" in failed["error"]["message"]
 for role,job,exit_code in (("failed_terminal","1a299701ddb-d253-472b",1),("diagnostic_terminal","1a299814cfc-d253-48a2",0)):
  terminal=json.loads(pathlib.Path(diagnostic[role]["path"]).read_text())
  assert terminal["job_id"]==job and terminal["exit_code"]==exit_code and terminal["output_complete"] is True and terminal["output_durable"] is True and terminal["cancelled"] is False and terminal["timed_out"] is False
 status_rows=[v.decode() for v in pathlib.Path(diagnostic["diagnostic_stdout"]["path"]).read_bytes().split(b"\0") if v]
 assert {v[3:] for v in status_rows}=={v["path"] for v in spec["pins"]}
 assert diagnostic["new_source_status_timeout_seconds"]==120 and diagnostic["fresh_before_and_after_source_gate_required"] is True
 with (out/"SOURCE_READ_DIAGNOSTIC.json").open("x") as f:json.dump({"verified":diagnostic,"prior_complete_paths":len(status_rows),"fresh_source_gate_follows":True},f,sort_keys=True)
 before=source_gate()
 for row in spec["v8_pair"]:
  p=pathlib.Path(row["path"]);a=pin_file(p)
  assert (a["bytes"],a["sha256"])==(row["bytes"],row["sha256"]),row["name"]
  assert os.environ.get(row["name"])==row["path"],"paired V8 environment mismatch"
 assert "CODEX_SKIP_BWRAP_BUILD" not in os.environ,"existing skip-build env prevents real bwrap admission"
 assert len(spec["builds"])==6 and sum(len(b["bins"]) for b in spec["builds"])==7
 print(json.dumps({"schema":"f49-native-dependency-build-start-v8","source_paths":len(spec["pins"]),"build_requests":6,"expected_bins":7,"changes_to_test_timeout_retry_selection_permissions":False}),flush=True)
 for build in spec["builds"]:
  identity=build["id"];stdout=out/(identity+".stdout.jsonl");stderr=out/(identity+".stderr.log")
  argv=["/home/qian-qi/.cargo/bin/cargo"]+build["argv"][1:]
  print(json.dumps({"starting":identity,"argv":argv}),flush=True)
  t=time.monotonic()
  with stdout.open("xb") as so,stderr.open("xb") as se:
   run=subprocess.run(argv,cwd=work,env=env,stdin=subprocess.DEVNULL,stdout=so,stderr=se,timeout=max(1,6900-(time.monotonic()-started)))
  record={"id":identity,"argv":argv,"returncode":run.returncode,"wall_seconds":time.monotonic()-t,"stdout":pin_file(stdout),"stderr":pin_file(stderr),"artifacts":[]}
  records.append(record)
  with (out/(identity+".RECEIPT.json")).open("x") as f:json.dump(record,f,sort_keys=True)
  if run.returncode!=0:
   with stderr.open("rb") as f:f.seek(max(0,stderr.stat().st_size-8192));tail=f.read(8192).decode("utf-8","replace")
   print(json.dumps({"build_failed":identity,"exit":run.returncode,"stderr_tail":tail}),flush=True)
   raise RuntimeError("normal build failed: "+identity+" exit "+str(run.returncode))
  selected=[];bwrap_cfg=False
  expected_manifest=str(repo/build["manifest"])
  with stdout.open("r",encoding="utf-8") as f:
   for line in f:
    msg=json.loads(line)
    if msg.get("reason")=="build-script-executed" and str(msg.get("package_id","")).startswith("path+file://"+str(work/"bwrap")+"#"):
     if "bwrap_available" in msg.get("cfgs",[]):bwrap_cfg=True
    if msg.get("reason")!="compiler-artifact" or msg.get("manifest_path")!=expected_manifest:continue
    target=msg.get("target",{})
    if "bin" not in target.get("kind",[]) or target.get("name") not in build["bins"] or not msg.get("executable"):continue
    p=pathlib.Path(msg["executable"]);assert p.is_absolute() and not p.is_symlink()
    assert os.path.commonpath((str(p),os.environ["CARGO_TARGET_DIR"]))==os.environ["CARGO_TARGET_DIR"]
    artifact={"name":target["name"],"package_id":msg["package_id"],"manifest_path":msg["manifest_path"],"fresh":msg["fresh"],"profile":msg["profile"],**pin_file(p,True)}
    for key in ("CARGO_BIN_EXE_"+target["name"],"CARGO_BIN_EXE_"+target["name"].replace("-","_")):
     if key in os.environ:
      bound=pathlib.Path(os.environ[key]);assert bound.is_absolute() and bound.resolve()==p.resolve(),"existing executable binding conflict: "+key
    selected.append(artifact);artifacts[target["name"]]=artifact
  assert len(selected)==len(build["bins"]) and {a["name"] for a in selected}==set(build["bins"]),"complete artifact names "+identity
  if identity=="linux_bwrap":assert bwrap_cfg,"normal bwrap_available build cfg absent"
  record["artifacts"]=selected;record["bwrap_available_observed"]=bwrap_cfg if identity=="linux_bwrap" else None
  with (out/(identity+".ARTIFACTS.json")).open("x") as f:json.dump(record,f,sort_keys=True)
  print(json.dumps({"completed":identity,"exit":0,"artifacts":selected}),flush=True)
 assert len(artifacts)==7
 a=artifacts["bwrap"];p=pathlib.Path(a["path"]);destination=p.parent/"codex-resources"/"bwrap"
 assert not destination.parent.is_symlink()
 destination.parent.mkdir(exist_ok=True)
 if destination.exists() or destination.is_symlink():
  d=pin_file(destination,True);assert d["bytes"]==a["bytes"] and d["sha256"]==a["sha256"],"existing bwrap resource conflict"
  staged=False
 else:
  with p.open("rb") as src,destination.open("xb") as dst:
   while True:
    block=src.read(1024*1024)
    if not block:break
    dst.write(block)
  os.chmod(destination,stat.S_IMODE(p.stat().st_mode));staged=True
  d=pin_file(destination,True);assert d["bytes"]==a["bytes"] and d["sha256"]==a["sha256"]
 bwrap_resource={"copied_new":staged,"source":a,"destination":d,"existing_digest_configuration_changed":False}
 after=source_gate();assert after==before
 normal=True
except Exception as exc:
 error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()[-8192:]}
result={"schema":"f49-native-dependency-build-result-v8","normal":normal,"exit":0 if normal else 1,"records":records,"artifacts":artifacts,"error":error,"source_pins":spec["pins"],"wall_seconds":time.monotonic()-started,"test_suite_executed":False,"new_features_or_integrity_bypass":False,"verified_project_v8_pair":spec["v8_pair"]}
result["recovery_observation"]=recovery_observation
result["resource_revision"]=spec["resource_revision"]
if normal:result["bwrap_resource"]=bwrap_resource
with (out/"RESULT.json").open("x") as f:json.dump(result,f,sort_keys=True)
print(json.dumps({"normal":normal,"completed_builds":sum(r["returncode"]==0 for r in records),"admitted_artifacts":len(artifacts),"result_path":str(out/"RESULT.json"),"error":error}),flush=True)
raise SystemExit(result["exit"])
