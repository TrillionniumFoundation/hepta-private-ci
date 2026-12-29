"""Verify saved failed encoder bytes only. No model import, forward, pooling or target reads."""
import hashlib,json,os,re,resource,sys,time,traceback,zipfile
from pathlib import Path
BASE=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-natural400-ranged-encoder-29c21622-20261226-v3")
ORIGINAL=BASE/"first_encoder_v3"
OUT=BASE/"first_encoder_v3_readback_v2"
ARCHIVE=BASE/"first_encoder_v3.original.zip"
ARCHIVE_PIN={"bytes":87379299,"sha256":"f34a162ffae3d07460b3ef87d6acf87ec084c58f202105cad93dc4efde4d299e"}
MANIFEST_PIN={"bytes":50756,"sha256":"3d4c1cedb9ba9d8e42413e13e3373852a61838e8ada596e726b38b8d0e5ac06d"}
SOURCE_PINS={"n4_return_pack.py":"546e9e7c333390ac4178df550b032c7be82546d32452e1465b17107370a05467","n4_fraction.py":"8eb130654e92ad3012ccdb9572a9309fd3bbae7a99a70507e5f6a433fa137d76","n4_return_reader.py":"579744e745e5f47e319bd9bf42c03d38393c9267074f25cbb9b175ff14c49426"}
start=time.monotonic();deadline=start+100
resource.setrlimit(resource.RLIMIT_CPU,(90,95))
resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
resource.setrlimit(resource.RLIMIT_FSIZE,(32*1024**2,32*1024**2))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):os.environ[k]="1"
job=os.environ.get("HEPTA_RUNTIME_JOB_ID")
OUT.mkdir(exist_ok=False)
files=[];total=0;primary=None;result=None
def check():
 if time.monotonic()>=deadline:raise RuntimeError("Readback bounded deadline")
def ident(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def put(name,raw):
 global total
 if type(raw) is not bytes or total+len(raw)>32*1024**2:raise ValueError("Readback output cap")
 path=OUT/name
 with path.open("xb") as f:
  view=memoryview(raw)
  while view:
   n=f.write(view)
   if not n:raise OSError("Short write without progress")
   view=view[n:]
  f.flush();os.fsync(f.fileno())
 if path.read_bytes()!=raw:raise OSError("Written readback bytes differ")
 row={"name":name,**ident(raw)};files.append(row);total+=len(raw);return row
def save(name,value):return put(name,(json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode())
def read(path,cap):
 if path.is_symlink():raise ValueError("No symlink original")
 with path.open("rb") as f:
  a=os.fstat(f.fileno())
  if a.st_nlink!=1 or not 0<=a.st_size<=cap:raise ValueError("Bounded singly linked original")
  raw=f.read(cap+1);b=os.fstat(f.fileno())
 if len(raw)!=a.st_size or (a.st_ino,a.st_dev,a.st_size,a.st_mtime_ns,a.st_ctime_ns)!=(b.st_ino,b.st_dev,b.st_size,b.st_mtime_ns,b.st_ctime_ns):raise ValueError("Original changed")
 return raw
def file_hash(path,cap):
 check()
 if path.is_symlink():raise ValueError("No symlink original")
 h=hashlib.sha256();n=0
 with path.open("rb") as f:
  a=os.fstat(f.fileno())
  if a.st_nlink!=1 or not 0<=a.st_size<=cap:raise ValueError("Bounded original")
  for block in iter(lambda:f.read(1024**2),b""):
   check();n+=len(block);h.update(block)
  b=os.fstat(f.fileno())
 if (a.st_ino,a.st_dev,a.st_size,a.st_mtime_ns,a.st_ctime_ns)!=(b.st_ino,b.st_dev,b.st_size,b.st_mtime_ns,b.st_ctime_ns) or n!=a.st_size:raise ValueError("Original changed")
 return {"bytes":n,"sha256":h.hexdigest()}
def fields(x):
 if type(x) is not dict or set(x)!={"object_id","dict_items"}:raise ValueError("Saved dictionary graph")
 out={}
 for k,v in x["dict_items"]:
  if type(k) is not str or k in out:raise ValueError("Unique named fields")
  out[k]=v
 return out
try:
 controls={}
 for name in ("FAILURE.json","PROCESS.json","RECEIPT.json","SOURCE_AFTER.json","ADMISSION.json","ALL_PUBLIC_INPUTS_READY.json","OUTPUT_INDEX.json","FULL_PREFIX_MANIFEST.json"):
  raw=read(ORIGINAL/name,1024**2);put("ORIGINAL_"+name,raw);controls[name]=json.loads(raw)
 mfraw=read(ORIGINAL/"FULL_PREFIX_MANIFEST.json",1024**2)
 if ident(mfraw)!=MANIFEST_PIN:raise ValueError("Original prefix manifest pin")
 if file_hash(ARCHIVE,96*1024**2)!=ARCHIVE_PIN:raise ValueError("Full original archive")
 members=dict(controls["FULL_PREFIX_MANIFEST.json"]["members"]);members["FULL_PREFIX_MANIFEST.json"]=MANIFEST_PIN
 rows=[]
 with zipfile.ZipFile(ARCHIVE) as z:
  if len(z.infolist())!=len(members) or set(z.namelist())!=set(members):raise ValueError("Exact archive members")
  for name in sorted(members):
   check();h=hashlib.sha256();n=0
   with z.open(name) as f:
    for block in iter(lambda:f.read(1024**2),b""):n+=len(block);h.update(block)
   got={"bytes":n,"sha256":h.hexdigest()}
   if got!=members[name] or file_hash(ORIGINAL/name,96*1024**2)!=got:raise ValueError("Archive/disk member mismatch "+name)
   rows.append({"name":name,**got})
 save("ARCHIVE_AND_FILES_READBACK.json",{"archive":ARCHIVE_PIN,"members":rows,"all_member_sha_crc_eof":True,"original_job_success":False})
 sources={}
 for name,pin in SOURCE_PINS.items():
  raw=read(ORIGINAL/"source"/name,1024**2)
  if hashlib.sha256(raw).hexdigest()!=pin:raise ValueError("Reader source pin "+name)
  sources[name]=ident(raw)
 save("READER_SOURCES.json",sources)
 sys.path.insert(0,str(ORIGINAL/"source"))
 import n4_return_pack as pack
 import n4_return_reader as reader
 index=pack.scan_log(ORIGINAL/"returns"/pack.FILE)
 captures=index["captures"]
 save("COMPLETE_CAPTURE_MANIFESTS.json",{"captures":captures,"frame_count":index["frame_count"],"bytes":index["bytes"],"last_frame_sha256":index["last_frame_sha256"]})
 rr=pack.RecordReader(index["path"])
 events=[];f32=[];expansions=[];cpu=0.0;wall=0.0;role_timing={}
 try:
  for loc in index["events"]:
   check();events.append(pack.parse_json(rr.raw(loc,loc["sha256"])))
  save("ORIGINAL_FRAME_EVENTS.json",events)
  requests={};returns={};exceptions=[]
  last_model=last_request=None
  for name,capture in captures.items():
   check();got=reader._expand_capture(capture,index,rr)
   data=fields(got["value"]) if name.startswith(("encoder_return_","encoder_f32_return_")) else None
   evidence={"name":name,"manifest":got["manifest"],"value":got["value"],"immutable_contents":[{"key":key,**ident(raw)} for key,raw in got["byte_values"].items()],"npy_contents":[{"key":key,**ident(raw)} for key,raw in got["array_bytes"].items()]}
   expansions.append({"name":name,"capture_sequence":capture["capture_sequence"],"frame":capture["frame"],"complete_graph_expanded":True,"immutable_content_bytes":sum(map(len,got["byte_values"].values())),"npy_contents":len(got["array_bytes"])})
   w=capture["capture_before_commit_wall_seconds"];c=capture["capture_before_commit_process_cpu_seconds"]
   wall+=w;cpu+=c;category="other"
   match=re.fullmatch(r"encoder_return_([0-9]{6})_(processor|model_forward|pooling)",name)
   if match:
    number=int(match[1]);role=match[2];category=role
    if data.get("id")!=number or data.get("role")!=role or number in returns:raise ValueError("Original return sequence/role")
    returns[number]={"id":number,"role":role,"name":name,"frame":capture["frame"]}
    if role=="model_forward":last_model=evidence
   elif re.fullmatch(r"encoder_request_[0-9]{6}",name):
    number=int(name.rsplit("_",1)[1]);requests[number]={"id":number,"name":name,"frame":capture["frame"]};last_request=evidence
   elif re.fullmatch(r"encoder_f32_return_[0-9]{3}",name):
    number=int(name.rsplit("_",1)[1]);row,mode=divmod(number,4)
    ref=data["raw_and_unit_f32le"];words=got["byte_values"][ref["python_bytes"]]
    if ref["length"]!=6144 or len(words)!=6144 or data["mode"]!=mode:raise ValueError("Original F32 shape/order")
    path=ORIGINAL/("embeddings/%02d_%d.f32"%(row,mode))
    if read(path,6144)!=words:raise ValueError("Original F32 export differs")
    f32.append({"index":number,"row":row,"mode":mode,"file":str(path),"identity":ident(words),"raw_sha256":hashlib.sha256(words[:3072]).hexdigest(),"unit_sha256":hashlib.sha256(words[3072:]).hexdigest(),"original_mtime_ns":path.stat().st_mtime_ns,"frame":capture["frame"],"saved_towers_before":data["towers_before"],"saved_towers_after":data["towers_after"]})
   elif name.startswith("encoder_exception_"):exceptions.append(evidence)
   d=role_timing.setdefault(category,{"captures":0,"before_commit_wall":0.0,"before_commit_process_cpu":0.0})
   d["captures"]+=1;d["before_commit_wall"]+=w;d["before_commit_process_cpu"]+=c
  save("ALL_CAPTURE_EXPANSION_READBACK.json",expansions)
  save("LAST_COMPLETE_MODEL_RETURN_GRAPH.json",last_model)
  save("LAST_COMPLETE_REQUEST_GRAPH.json",last_request)
  save("ORIGINAL_EXCEPTIONS.json",exceptions)
  save("ORIGINAL_F32_PAIRS.json",f32)
 finally:rr.close()
 if set(requests)!=set(returns) or sorted(returns)!=list(range(1,len(returns)+1)):raise ValueError("Actual prefix has unmatched or nonsequential recorded calls")
 if [x["index"] for x in f32]!=list(range(len(f32))):raise ValueError("Original F32 prefix")
 counts={role:sum(x["role"]==role for x in returns.values()) for role in ("processor","model_forward","pooling")}
 for number,row in returns.items():
  if row["role"]!=("processor","model_forward","pooling")[(number-1)%3]:raise ValueError("Actual fixed stage order")
 intents=[x for x in events if x["tag"]=="encoder_call_intent"]
 if len(intents)!=len(returns):raise ValueError("An intent cannot substitute for an actual returned call")
 for e in intents:
  d=e["data"];row=returns.get(d["id"])
  if row is None or row["role"]!=d["role"] or d["request_capture"]!=requests[d["id"]]["name"]:raise ValueError("Intent/request/return mismatch")
 save("ORIGINAL_CALLS_AND_COUNTS.json",{"requests":list(requests.values()),"returns":list(returns.values()),"intents":intents,"matched_completed_calls_by_role":counts,"all_actual_prefix_calls_have_complete_return":True})
 process=controls["PROCESS.json"];receipt=controls["RECEIPT.json"]
 if process["status"]!="FAILED" or receipt["status"]!="FAILED" or controls["SOURCE_AFTER.json"]["same"] is not True:raise ValueError("Original failed identity changed")
 if receipt["original_archive"]!={"path":str(ARCHIVE),**ARCHIVE_PIN,"members":len(members),"all_member_SHA_CRC_EOF":True,"private_target_payloads_in_archive":False}:raise ValueError("Original archive receipt")
 result={"schema":"natural400.encoder-failed-prefix-readback.v1","status":"PASSED_READ_ONLY_VERIFICATION_OF_FAILED_ORIGINAL","original_job":"1a2b43f0eed-d253-34812","original_status":"FAILED","original_archive":receipt["original_archive"],"original_manifest":MANIFEST_PIN,"original_source_manifest_sha256":"3a3203bf7fc9d42323e110dbbb9c198885aa8f4d6e96ef1a14467383fc6f5593","source_after_same":True,"frame_count":index["frame_count"],"complete_capture_count":len(captures),"complete_event_count":len(events),"immutable_record_count":len(index["records"]),"retained_frame_bytes":index["bytes"],"complete_call_counts":counts,"f32_pairs":len(f32),"last_complete_call":returns[max(returns)],"last_model_capture":last_model["name"],"last_request_capture":last_request["name"],"exception_captures":len(exceptions),"all_calls_matched":True,"all_f32_original_words_matched":True,"timing":{"original_process_wall":process["wall_seconds"],"original_process_cpu_user":process.get("cpu_user_seconds"),"original_process_cpu_system":process.get("cpu_system_seconds"),"original_peak_rss":process.get("peak_rss_bytes"),"original_all_public_inputs_ready_mtime_ns":(ORIGINAL/"ALL_PUBLIC_INPUTS_READY.json").stat().st_mtime_ns,"capture_before_commit_wall_sum":wall,"capture_before_commit_process_cpu_sum":cpu,"by_capture_category":role_timing,"scope":"Capture timing is before commit; excludes tensor_words conversion, finish fsync/readback, model/processor/pooling durations and admission. PROCESS did not record total CPU/RSS. No residual wall is attributed to model compute."},"model_replays":0,"new_pooling":0,"new_target_reads":0,"new_foundation_calls":0,"original_success_relabelled":False,"next_stage_feasibility_scope":"Only retained last request/model graphs and all original F32 words were checked. Recovery/pooling/remaining forwards require separately frozen source and authority."}
 save("RESULT.json",result)
except BaseException as e:
 primary={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
 try:save("FAILURE.json",primary)
 except BaseException:pass
finally:
 process={"status":"PASSED" if primary is None else "FAILED","error":primary,"wall_seconds":time.monotonic()-start,"normal_job_before":job,"normal_job_after":os.environ.get("HEPTA_RUNTIME_JOB_ID"),"model_calls":0,"new_target_reads":0,"files":list(files)}
 try:save("PROCESS.json",process)
 except BaseException as e:primary=primary or {"type":type(e).__name__,"message":str(e)}
 try:save("FILE_MANIFEST.json",{"members":list(files),"status":"PASSED" if primary is None else "FAILED","original_job_stays_failed":True})
 except BaseException as e:primary=primary or {"type":type(e).__name__,"message":str(e)}
print(json.dumps({"status":"PASSED" if primary is None else "FAILED","output":str(OUT),"original_status":"FAILED","actual_prefix_counts":None if result is None else result["complete_call_counts"],"error":primary},sort_keys=True),flush=True)
raise SystemExit(0 if primary is None else 1)
