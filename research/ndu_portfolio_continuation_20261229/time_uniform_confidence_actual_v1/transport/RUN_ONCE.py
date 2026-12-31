"""Validate a frozen eight-test RUN, supervise once, and retain original evidence."""
import argparse,json,os,re,resource,signal,sys,time,xml.etree.ElementTree as ET
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from retention import META_CAP,LOG_CAP,exact,pin,read,reserve,reserved_json,json_put,put,inventory,resource_state
from completion_supervisor import FirstError,supervise
START=time.monotonic()
END=START+270
class TreeDeadline(BaseException):pass
def clock(signum=None,frame=None):
 if signum is not None or time.monotonic()>=END:raise TreeDeadline("WHOLE_TREE_270_SECONDS")
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--run",required=True);ap.add_argument("--run-sha256",required=True);a=ap.parse_args()
 raw=read(a.run,META_CAP)
 if pin(raw)["sha256"]!=a.run_sha256:raise ValueError("RUN_PIN")
 run=json.loads(raw)
 if run["schema"]!="hepta.anytime8.finite-run.v1":raise ValueError("RUN_SCHEMA")
 root=Path(run["actual_root"]);target=Path(run["target_root"]);repo=Path(run["repo"])
 if root.exists() or target.exists():raise FileExistsError("FRESH_EXACT_OWNED_ROOTS")
 os.umask(0o022);os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 resource.setrlimit(resource.RLIMIT_AS,(16*1024**3,16*1024**3))
 resource.setrlimit(resource.RLIMIT_FSIZE,(1024**3,1024**3))
 fs=os.statvfs(root.parent)
 if fs.f_bavail*fs.f_frsize<16*1024**3:raise ValueError("SIXTEEN_GIB_FREE")
 root.mkdir(mode=0o700)
 reservations={n:META_CAP for n in ("TERMINAL_V1.json","CHILD_RECEIPT_V1.json","MANIFEST_V1.json",
  "SUPERVISION_V1.json","SOURCE_BEFORE_V1.json","SOURCE_AFTER_V1.json",
  "RESOURCE_BEFORE_V1.json","RESOURCE_AFTER_V1.json","JUNIT_REVIEW_V1.json","CAPACITY_V1.json")}
 reservations.update({"stdout.log":LOG_CAP,"stderr.log":LOG_CAP})
 for name,cap in reservations.items():reserve(root/name,cap)
 json_put(root/"RESERVATIONS_V1.json",{"files":reservations,"failure_files_kept":True,
   "physical_preallocation":True,"sigkill_terminal_guarantee":False})
 put(root/"RUN_FREEZE_V1.json",raw)
 failure=FirstError();supervision=None;test_attempted=False;junit=None;before=None;after=None;source_after_exact=None
 reports={"schema":"hepta.anytime8.actual-terminal.v1","passed":False,"test_command_attempted":False,
   "old_unknown_replayed":False,"scientific_tests":None,"scope":"ONLY_EIGHT_FROZEN_TESTS"}
 signal.signal(signal.SIGALRM,clock);signal.setitimer(signal.ITIMER_REAL,max(0.001,END-time.monotonic()))
 def git(label,args):
  limit=min(10,END-time.monotonic()-10)
  if limit<=0:raise TreeDeadline("NO_PREFLIGHT_BUDGET")
  r=supervise({"schema":"hepta.completion-supervisor-command.v1",
   "argv":["/usr/bin/git","-c","maintenance.auto=false","-c","gc.auto=0","-C",str(repo),*args],
   "deadline_seconds":limit,"stdout":str(root/("git_"+label+".stdout.log")),
   "stderr":str(root/("git_"+label+".stderr.log"))})
  json_put(root/("git_"+label+".receipt.json"),r)
  if not r["passed"] or not r["complete_tree_quiescent"]:raise RuntimeError("GIT_PREFLIGHT:"+label)
  return read(root/("git_"+label+".stdout.log"),META_CAP).decode()
 def source_snapshot():
  rows=[]
  for row in run["source_pins"]:
   exact(row["path"],row);rows.append({k:row[k] for k in ("path","bytes","sha256")})
  for link in run["source_symlinks"]:
   if not Path(link["path"]).is_symlink() or os.readlink(link["path"])!=link["target"]:raise ValueError("SOURCE_SYMLINK_IDENTITY")
   rows.append(link)
  return rows
 try:
  own=resource_state()
  if own["rlimit_as"]!=[16*1024**3,16*1024**3]:raise ValueError("AS_LIMIT")
  reserved_json(root/"RESOURCE_BEFORE_V1.json",own)
  before=source_snapshot();reserved_json(root/"SOURCE_BEFORE_V1.json",before)
  if git("head",["rev-parse","HEAD"]).strip()!=run["base_commit"]:raise ValueError("BASE_COMMIT")
  changed=set(git("changed",["diff","--name-only","HEAD","--"]).splitlines())
  changed.update(git("untracked",["ls-files","--others","--exclude-standard"]).splitlines())
  if changed!=set(run["changed_files"]):raise ValueError("EXACT_FIVE_CHANGED_FILES")
  test_source=read(run["test_source_path"],META_CAP).decode()
  observed=re.findall(r"#\[test\]\s*fn\s+([a-z0-9_]+)\s*\(",test_source)
  names=[run["test_namespace"]+x for x in observed]
  if names!=run["selected_tests"] or len(set(names))!=8:raise ValueError("EIGHT_LITERAL_TESTS")
  expected_filter="test(/^"+re.escape(run["test_namespace"])+"("+("|".join(re.escape(x) for x in observed))+")$/)"
  argv=["/home/qian-qi/.cargo/bin/just","test","-p","codex-hepta-bellman-operator",
        "--lib","--locked","--test-threads","1","--retries","0","--color","never","--no-tests","fail",
        "-E",expected_filter]
  if run["test_argv"]!=argv:raise ValueError("EXACT_FILTERED_ARGV")
  json_put(root/"SELECTED_TESTS_V1.json",{"tests":names,"argv":argv,
    "fixed_old_six_selected":False,"native_count_selected":False,"retries":0})
  target.mkdir(mode=0o700);(target/"tmp").mkdir()
  os.environ["GIT_OPTIONAL_LOCKS"]="0";os.environ["GIT_TERMINAL_PROMPT"]="0"
  os.chdir(repo)
  child=[run["python"],"-B","-I",run["logged_child"],"--run",a.run,"--run-sha256",a.run_sha256]
  available=min(250,END-time.monotonic()-10)
  if available<245:raise TreeDeadline("FULL_CHILD_BUDGET_UNAVAILABLE")
  test_attempted=True;reports["test_command_attempted"]=True
  supervision=supervise({"schema":"hepta.completion-supervisor-command.v1","argv":child,
      "deadline_seconds":available,"stdout":str(root/"child_control.stdout.log"),
      "stderr":str(root/"child_control.stderr.log")})
  reserved_json(root/"SUPERVISION_V1.json",supervision)
  if not supervision["passed"] or not supervision["complete_tree_quiescent"]:
   raise RuntimeError("TEST_TREE_SUPERVISION")
  child_receipt=json.loads(read(root/"CHILD_RECEIPT_V1.json",META_CAP))
  if child_receipt["passed"] is not True or child_receipt["returncode"]!=0:
   raise RuntimeError("CHILD_TEST_RECEIPT")
  for label in ("stdout","stderr"):
   data=read(root/(label+".log"),LOG_CAP)
   if len(data)!=child_receipt["streams"][label]["stored_bytes"]:
    raise ValueError("STREAM_RECEIPT_BYTES")
  jp=target/"nextest/local/junit.xml"
  xml=read(jp,2*1024**2);put(root/"JUNIT.xml",xml,2*1024**2)
  document=ET.fromstring(xml);cases=list(document.iter("testcase"))
  found=[c.attrib.get("name") for c in cases]
  bad=[]
  for c in cases:
   if any(list(c.iter(tag)) for tag in ("failure","error","skipped","rerunFailure","rerunError")):
    bad.append(c.attrib.get("name"))
  if len(cases)!=8 or sorted(found)!=sorted(names) or bad:
   raise ValueError("EXACT_EIGHT_JUNIT_PASSES")
  junit={"passed":True,"names":found,"junit":pin(xml),"tests":8,"failures":0,
         "retries_requested":0,"old_unknown_tests_selected":False}
  reserved_json(root/"JUNIT_REVIEW_V1.json",junit)
  reports["scientific_tests"]=8
  clock()
 except BaseException as error:failure.remember("execution",error)
 finally:
  signal.setitimer(signal.ITIMER_REAL,0)
 for phase,action in (
  ("source_after",lambda:reserved_json(root/"SOURCE_AFTER_V1.json",source_snapshot())),
  ("resource_after",lambda:reserved_json(root/"RESOURCE_AFTER_V1.json",resource_state()))):
  try:
   action()
   if phase=="source_after":source_after_exact=True
  except BaseException as error:
   if phase=="source_after":source_after_exact=False
   failure.remember(phase,error)
 try:
  clock()
  target_rows=[];target_bytes=0
  if target.exists():
   for p in target.rglob("*"):
    if p.is_dir() and not p.is_symlink():continue
    if p.is_symlink() or not p.is_file():raise ValueError("BUILD_TARGET_SPECIAL_FILE")
    n=p.stat().st_size;target_rows.append(n);target_bytes+=n
    if len(target_rows)>20000 or target_bytes>8*1024**3:raise ValueError("POSTHOC_TARGET_CAP")
    clock()
  cap={"target_regular_files":len(target_rows),"target_bytes":target_bytes,
       "target_limit_bytes":8*1024**3,"target_limit_is_posthoc":True,
       "disk_quota_enforced":False,"preallocated_log_bytes":8*1024**2}
  reserved_json(root/"CAPACITY_V1.json",cap)
  inv=inventory(root)
  members=[x for x in inv["files"] if x["path"] not in ("MANIFEST_V1.json","TERMINAL_V1.json")]
  mp=reserved_json(root/"MANIFEST_V1.json",{"schema":"hepta.anytime8.actual-members.v1",
     "members":members,"excludes_self_and_terminal":True,
     "retained_before_final_upper_bytes":inv["bytes"],"all_originals_retained":True})
  reports.update({"manifest":mp,"retained_upper_bytes":inv["bytes"],
                  "target":cap,"source_after_exact":source_after_exact})
 except BaseException as error:failure.remember("retention",error)
 reports.update({"passed":failure.primary is None and junit is not None,
      "supervision":supervision,"test_command_attempted":test_attempted,
      "junit":junit,"primary_error":failure.record(),"elapsed_seconds":time.monotonic()-START})
 try:terminal_pin=reserved_json(root/"TERMINAL_V1.json",reports)
 except BaseException as error:failure.remember("terminal_write",error)
 if failure.primary is not None:raise failure.primary.with_traceback(failure.tb)
 clock()
 print(json.dumps({"passed":True,"root":str(root),"terminal":terminal_pin,"tests":8,
                   "complete_tree_quiescent":True}),flush=True)
 clock()
if __name__=="__main__":main()
