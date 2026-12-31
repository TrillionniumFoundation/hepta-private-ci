"""Read-only recovery of the existing eight-test XML and full failed-run originals."""
import argparse,base64,hashlib,json,os,pathlib,re,resource,signal,stat,time,xml.etree.ElementTree as ET,zipfile,zlib
START=time.monotonic();USED=0
C=pathlib.Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
A=C/"execution/time_uniform_confidence_tests_v1"
OUT=C/"execution/time_uniform_confidence_readonly_recovery_v1"
def clock():
 if time.monotonic()-START>45:raise TimeoutError("READONLY_RECOVERY_45_SECONDS")
def alarm(s,f):raise TimeoutError("READONLY_RECOVERY_45_SECONDS")
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def stamp(s):return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def read(p,cap=2*1024**2):
 global USED
 p=pathlib.Path(p);clock();s=p.lstat()
 if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or s.st_size>cap:raise ValueError("REGULAR_PIN_FILE:"+str(p))
 b=p.read_bytes();USED+=len(b)
 if USED>384*1024**2 or stamp(p.lstat())!=stamp(s):raise ValueError("READ_BUDGET_OR_CHANGE")
 return b
def exact(p,e,cap=2*1024**2):
 b=read(p,cap)
 if pin(b)!={k:e[k] for k in ("bytes","sha256")}:raise ValueError("EXACT_ORIGINAL:"+str(p))
 return b
def write(name,b):
 if len(b)>16*1024**2:raise ValueError("COLLECTION_FILE_CAP")
 with (OUT/name).open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(b)
def jwrite(name,v):return write(name,(json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
ap=argparse.ArgumentParser();ap.add_argument("--inputs",required=True);ap.add_argument("--inputs-sha256",required=True);a=ap.parse_args()
ib=read(pathlib.Path(a.inputs));I=json.loads(ib)
if pin(ib)["sha256"]!=a.inputs_sha256 or I["schema"]!="hepta.anytime8.readonly-recovery-inputs.v1":raise ValueError("INPUT_PIN_SCHEMA")
auth=I["source_authority_safe_projection"]
if auth["job_id"]!="1a2cb80d80b-13a23-3249" or auth["state"]!="failed" or auth["exit_code"]!=1 or auth["output_complete"] is not True or auth["output_durable"] is not True:raise ValueError("ORIGINAL_FAILED_AUTHORITY")
if OUT.exists():raise FileExistsError("FRESH_RECOVERY_DIRECTORY")
os.umask(0o022);os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE,(16*1024**2,16*1024**2))
OUT.mkdir(mode=0o700)
signal.signal(signal.SIGALRM,alarm);signal.setitimer(signal.ITIMER_REAL,45)
try:
 manifest_raw=exact(A/"MANIFEST_V1.json",{"bytes":3896,"sha256":"9f6ae9952ec513a97de2aaaf8fd8c44d9ec2a4922a5028e8000201e9eb7114b3"})
 terminal_raw=exact(A/"TERMINAL_V1.json",{"bytes":2947,"sha256":"ed9070af8ef66347310fb5812e146db739cfa8745f33bfff9ad739a572b534d0"})
 manifest=json.loads(manifest_raw);terminal=json.loads(terminal_raw)
 if terminal["passed"] is not False or terminal["scientific_tests"] is not None or terminal["primary_error"]["type"]!="FileNotFoundError":raise ValueError("PRESERVE_ORIGINAL_FAILURE")
 rows=manifest["members"]+[{"path":"MANIFEST_V1.json",**pin(manifest_raw)},{"path":"TERMINAL_V1.json",**pin(terminal_raw)}]
 if len(rows)!=26 or len({r["path"] for r in rows})!=26:raise ValueError("EXACT_ORIGINAL_26")
 members=[]
 for row in rows:
  if pathlib.Path(row["path"]).is_absolute() or ".." in pathlib.Path(row["path"]).parts:raise ValueError("ORIGINAL_NAME")
  b=exact(A/row["path"],row);members.append({"path":"original_actual/"+row["path"],"original_path":str(A/row["path"]),**pin(b),"base64":base64.b64encode(b).decode()})
 run_raw=read(A/"RUN_FREEZE_V1.json")
 if pin(run_raw)["sha256"]!=I["source_run_sha256"]:raise ValueError("FROZEN_RUN")
 run=json.loads(run_raw);selected=json.loads(read(A/"SELECTED_TESTS_V1.json"))
 if selected["tests"]!=run["selected_tests"] or selected["argv"]!=run["test_argv"] or selected["retries"]!=0 or selected["fixed_old_six_selected"] is not False or selected["native_count_selected"] is not False:raise ValueError("EXACT_SELECTION")
 before=read(A/"SOURCE_BEFORE_V1.json");after=read(A/"SOURCE_AFTER_V1.json")
 if before!=after or terminal["source_after_exact"] is not True:raise ValueError("SOURCE_BEFORE_AFTER")
 current=[]
 for row in run["source_pins"]:
  exact(row["path"],row,64*1024**2);current.append({k:row[k] for k in ("path","bytes","sha256")})
 for link in run["source_symlinks"]:
  p=pathlib.Path(link["path"])
  if not p.is_symlink() or os.readlink(p)!=link["target"]:raise ValueError("SOURCE_LINK")
 if len(current)!=137:raise ValueError("SOURCE_COUNT")
 child=json.loads(read(A/"CHILD_RECEIPT_V1.json"));sup=json.loads(read(A/"SUPERVISION_V1.json"))
 if child["passed"] is not True or child["returncode"]!=0 or child["command_spawn_attempts"]!=1 or child["streams_truncated"] is not False:raise ValueError("ORIGINAL_CHILD")
 if sup["passed"] is not True or sup["complete_tree_quiescent"] is not True or sup["scientific_exit_code"]!=0 or sup["leader_left_descendants"] is not False:raise ValueError("ORIGINAL_ECHILD")
 logs={}
 for label in ("stdout","stderr"):
  b=read(A/(label+".log"),4*1024**2);logs[label]=b.decode()
  if len(b)!=child["streams"][label]["seen_bytes"] or len(b)!=child["streams"][label]["stored_bytes"]:raise ValueError("COMPLETE_TEST_STREAM")
 xml=exact(pathlib.Path(I["junit_original"]["path"]),I["junit_original"])
 doc=ET.fromstring(xml);cases=list(doc.iter("testcase"));names=[c.attrib["name"] for c in cases]
 if len(cases)!=8 or len(set(names))!=8 or sorted(names)!=sorted(selected["tests"]):raise ValueError("EXACT_EIGHT_XML_NAMES")
 if doc.attrib.get("tests")!="8" or any(doc.attrib.get(k)!="0" for k in ("skipped","failures","errors")):raise ValueError("EXACT_XML_TOTALS")
 if any(list(c.iter(tag)) for c in cases for tag in ("failure","error","skipped","rerunFailure","rerunError")):raise ValueError("XML_FAILURE_OR_RETRY")
 uid=doc.attrib["uuid"]
 if "Nextest run ID "+uid+" with nextest profile: local" not in logs["stderr"]:raise ValueError("RUN_UUID_LOG_LINK")
 passes=re.findall(r"^\s*PASS .+ codex-hepta-bellman-operator (\S+)$",logs["stderr"],re.M)
 if sorted(passes)!=sorted(names) or "8 tests run: 8 passed, 136 skipped" not in logs["stderr"]:raise ValueError("EXACT_ORIGINAL_LOG")
 for label in ("stdout","stderr"):
  b=I["outer_streams"][label].encode()
  if len(b)!=auth["log_bytes"][label]["seen"] or len(b)!=auth["log_bytes"][label]["stored"]:raise ValueError("OUTER_STREAM_IDENTITY")
  members.append({"path":"original_host/"+label+".log","original_path":None,"provenance":"exact h_process_read bytes from source_job_id",**pin(b),"base64":base64.b64encode(b).decode()})
 members.append({"path":"recovered_existing/JUNIT.xml","original_path":I["junit_original"]["path"],**pin(xml),"base64":base64.b64encode(xml).decode()})
 for row in rows:exact(A/row["path"],row)
 exact(pathlib.Path(I["junit_original"]["path"]),I["junit_original"])
 store_root=pathlib.Path(I["junit_original"]["path"]).parent.parent
 store_files=[]
 for p in sorted(store_root.rglob("*")):
  if p.is_dir() and not p.is_symlink():continue
  if p.is_symlink() or not p.is_file():raise ValueError("NEXTEST_STORE_TYPE")
  store_files.append({"path":str(p),"bytes":p.stat().st_size})
  if len(store_files)>1024 or sum(x["bytes"] for x in store_files)>8*1024**2:raise ValueError("NEXTEST_STORE_CAP")
 try:os.waitpid(-1,os.WNOHANG);raise RuntimeError("UNEXPECTED_CHILD")
 except ChildProcessError:quiet=True
 actual_bytes=sum(r["bytes"] for r in rows);host_bytes=sum(len(v.encode()) for v in I["outer_streams"].values())
 if actual_bytes+len(xml)+host_bytes>16*1024**2 or host_bytes>128*1024:raise ValueError("COMPLETE_RETAINED_BOUND")
 review={"schema":"hepta.anytime8.readonly-recovery-review.v1","status":"EXACT_EIGHT_TEST_ORIGINALS_RECOVERED_ORIGINAL_H_FAILED","passed_readonly_recovery":True,"source_job_id":I["source_job_id"],"original_H_state":"failed","original_H_exit_code":1,"original_terminal_passed":False,"original_scientific_tests_field":None,"original_first_error":terminal["primary_error"],"original_test_child_exit_code":0,"original_command_spawn_attempts":1,"original_tree_ECHILD":True,"exact_junit_tests":names,"junit":pin(xml),"junit_original_path":I["junit_original"]["path"],"nextest_run_uuid":uid,"exact_junit_passes":8,"test_failures":0,"test_retries":0,"other_tests_skipped_in_original_log":136,"source_pins_unchanged":137,"source_before_after":pin(before),"current_source":current,"resources":[json.loads(read(A/n)) for n in ("RESOURCE_BEFORE_V1.json","RESOURCE_AFTER_V1.json")],"retention":{"original_actual_files":26,"original_actual_bytes":actual_bytes,"host_stream_bytes":host_bytes,"recovered_XML_bytes":len(xml),"nextest_store_files":store_files,"build_target_observation":json.loads(read(A/"CAPACITY_V1.json"))},"original_scope_static_calls":{"radius":23,"budget":4,"measured_call_counter":None},"new_test_compiler_formatter_calls":0,"complete_tree_quiescent":quiet,"scope":"Eight finite Rust tests only. Original failed collection and all null fields are retained; no natural calibration or old UNKNOWN qualification."}
 rp=jwrite("RECOVERY_REVIEW_V1.json",review)
 packet={"schema":"hepta.anytime8.recovered-original-byte-packet.v1","members":members,"member_count":29,"original_bytes":sum(r["bytes"] for r in members),"recovery_review":rp,"all_originals_unchanged":True}
 raw=(json.dumps(packet,sort_keys=True,indent=2)+"\n").encode();pp=write("ORIGINAL_BYTE_PACKET_V1.json",raw)
 g=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
 mp=jwrite("ORIGINAL_BYTE_MAP_V1.json",{**{k:v for k,v in packet.items() if k!="members"},"members":[{k:v for k,v in r.items() if k!="base64"} for r in members],"packet":pp,"packet_git_blob":g})
 clock();print(json.dumps({"passed_readonly_recovery":True,"original_H_exit_code":1,"existing_tests_passed":8,"additional_test_calls":0,"root":str(OUT),"packet":pp,"packet_git_blob":g,"review":rp,"map":mp}),flush=True);clock()
finally:signal.setitimer(signal.ITIMER_REAL,0)
