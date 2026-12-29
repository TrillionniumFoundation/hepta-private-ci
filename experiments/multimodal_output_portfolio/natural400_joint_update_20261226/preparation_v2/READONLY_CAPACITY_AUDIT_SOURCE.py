"""Read only original aggregate bytes; never import source, numpy, bank or model."""
import collections, hashlib, json, os, pathlib, struct, sys, time, traceback
ROOT=pathlib.Path("/home/qian-qi/work/ndu-natural400-joint-one-update-29c21622-20261226-v1/first_training_v1")
OUT=pathlib.Path("/home/qian-qi/work/ndu-natural400-joint-capacity-audit-29c21622-20261226-v1")
FRAME=struct.Struct("<8sBQQ32s32s"); REC=struct.Struct("<BQ32s")
EXPECTED="ce19bf45d90d2604ecd99e66edf876e67b92f429d5db2a09e294982b8f6fe211"
START=time.monotonic()
def compact(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()
def write(name,raw):
 p=OUT/name
 with p.open("xb") as f:
  view=memoryview(raw)
  while view:
   n=f.write(view)
   if not isinstance(n,int) or n<=0:raise OSError("write stalled")
   view=view[n:]
  f.flush();os.fsync(f.fileno())
 if p.read_bytes()!=raw:raise OSError("audit readback")
def add(table,key,n):
 r=table.setdefault(key,{"frames":0,"bytes":0,"max_frame_bytes":0,"begin_bytes":0,"max_begin_bytes":0,
 "commit_bytes":0,"content_bytes":0,"content_records":0})
 r["frames"]+=1;r["bytes"]+=n["bytes"];r["max_frame_bytes"]=max(r["max_frame_bytes"],n["bytes"])
 for k in ("begin_bytes","commit_bytes","content_bytes","content_records"):r[k]+=n[k]
 r["max_begin_bytes"]=max(r["max_begin_bytes"],n["begin_bytes"])
def run():
 OUT.mkdir(exist_ok=False);write("AUDIT_SOURCE.py",sys.stdin.buffer.read())
 admission={"root":str(ROOT),"created":str(OUT),"source_imports":0,"models":0,"bank_reads":0,
 "semantic_array_decodes":0,"scope":"full original frame hashes/lengths and call metadata only",
 "job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID")}
 write("ADMISSION.json",compact(admission))
 mfraw=(ROOT/"FILE_MANIFEST.json").read_bytes();mf=json.loads(mfraw)
 write("OUTER_FILE_MANIFEST.original.json",mfraw)
 procraw=(ROOT/"science/PROCESS.json").read_bytes()
 if hashlib.sha256(procraw).hexdigest()!=mf["files"]["science/PROCESS.json"]["sha256"]:raise ValueError("process binding")
 write("PROCESS.original.json",procraw)
 proc=json.loads(procraw)
 failure=json.loads((ROOT/"science/FAILURE.json").read_bytes())
 counts=json.loads((ROOT/"science/ACTUAL_COUNTS.json").read_bytes())
 write("ACTUAL_COUNTS.original.json",compact(counts))
 path=ROOT/"science/records/RETURNS.frames";before=path.stat();whole=hashlib.sha256()
 def exact(f,n):
  raw=f.read(n)
  if len(raw)!=n:raise ValueError("truncated original")
  whole.update(raw);return raw
 groups={};kinds={};record_types=collections.Counter();roles=collections.Counter()
 last=[];complete={};frame_count=0;capture_count=0;event_count=0;prev=bytes(32)
 part=collections.Counter();max_case=0;max_phase=0;max_operation=0
 with path.open("rb") as f:
  if exact(f,8)!=b"HN4AF02\n":raise ValueError("magic")
  while f.tell()<before.st_size:
   start=f.tell();head=exact(f,FRAME.size)
   magic,kind,seq,bl,bh,old=FRAME.unpack(head)
   if magic!=b"N4FRAME2" or kind not in (1,2) or seq!=frame_count+1 or old!=prev or bl>(8<<20):raise ValueError("header")
   braw=exact(f,bl)
   if hashlib.sha256(braw).digest()!=bh:raise ValueError("begin hash")
   b=json.loads(braw);digest=hashlib.sha256(head+braw);nc=0;nb=0
   while True:
    hdr=exact(f,REC.size);code,length,h=REC.unpack(hdr)
    if length>(64<<20) or f.tell()+length>before.st_size:raise ValueError("record bounds")
    raw=exact(f,length)
    if hashlib.sha256(raw).digest()!=h:raise ValueError("record hash")
    if code==255:
     end=json.loads(raw)
     if end["frame_prefix_sha256"]!=digest.hexdigest() or end["frame_prefix_bytes"]!=f.tell()-length-REC.size-start or end["new_content_records"]!=nc:raise ValueError("commit prefix")
     if end["frame_sequence"]!=seq or end["begin_sha256"]!=bh.hex():raise ValueError("commit binding")
     digest.update(hdr);digest.update(raw);break
    if code not in (1,2,3,4):raise ValueError("record type")
    digest.update(hdr);digest.update(raw);nc+=1;nb+=length
    record_types[str(code)]+=length
   frame_count+=1;prev=digest.digest()
   item={"bytes":f.tell()-start,"begin_bytes":bl,"commit_bytes":length,"content_bytes":nb,"content_records":nc}
   for k,v in item.items():part[k]+=v
   if kind==1:
    event_count+=1;tag=b["tag"];meta=b["data"]
    op=meta.get("operation","") if type(meta) is dict else ""
    phase=meta.get("phase","") if type(meta) is dict else ""
    key="event:"+tag+":"+phase+":"+op
    last.append({"frame":seq,"offset":start,"tag":tag,"operation":op,"phase":phase,
       "id":meta.get("id") if type(meta)is dict else None,"bytes":item["bytes"]})
   else:
    capture_count+=1;meta=b["computation_returned"] or {};op=meta.get("operation","");phase=meta.get("phase","")
    role=meta.get("role","snapshot")
    key="capture:"+role+":"+phase+":"+op
    roles[role]+=1
    if role=="actual_return_before_any_assert" and end["status"]=="complete":
     cid=meta["id"]
     if cid in complete:raise ValueError("duplicate actual return")
     complete[cid]={"capture":b["name"],"operation":op,"phase":phase,"case":meta["case"]}
    max_case=max(max_case,len(meta.get("case","")));max_phase=max(max_phase,len(phase));max_operation=max(max_operation,len(op))
   add(groups,key,item);add(kinds,"event" if kind==1 else "capture",item)
   last=last[-12:]
 if whole.hexdigest()!=EXPECTED:raise ValueError("whole original hash")
 after=path.stat()
 if (before.st_size,before.st_mtime_ns,before.st_ino)!=(after.st_size,after.st_mtime_ns,after.st_ino):raise ValueError("changed original")
 completed_index={"calls":{str(k):v for k,v in sorted(complete.items())},
 "captures_attempted":capture_count,"last_return_sha256":"0"*64,"total_raw_bytes":before.st_size}
 finish_raw=compact({"event_sequence":event_count+1,"tag":"complete_return_index","data":completed_index})
 result={"schema":"natural400.joint.readonly-capacity-audit.v1","passed":True,
 "original_scope":"metadata and original byte identity; no numerical recomputation or value selection",
 "original_job":"1a2b17e8166-d253-2de63","original_status":"FAILED",
 "original_frames":{"bytes":before.st_size,"sha256":whole.hexdigest(),"frame_count":frame_count,
 "capture_count":capture_count,"event_count":event_count,"last_frame_sha256":prev.hex()},
 "byte_partition":dict(part),"record_payload_by_kind":dict(record_types),"by_kind":kinds,"groups":groups,
 "complete_return_count":len(complete),"complete_return_index_compact_bytes_at_failure":len(finish_raw),
 "max_actual_case_chars":max_case,"max_actual_phase_chars":max_phase,"max_actual_operation_chars":max_operation,
 "last_events":last,
 "process_control":{k:v for k,v in proc.items() if k not in ("actual_counts","actual_counts_final","counts","source_after","environment_after")},
 "failure":{"type":failure["type"],"message":failure["message"],"traceback":failure["traceback"]},
 "original_process_sha256":hashlib.sha256(procraw).hexdigest(),"read_wall_seconds":time.monotonic()-START}
 write("RESULT.json",compact(result))
 print(json.dumps({"passed":True,"output":str(OUT),"result_bytes":(OUT/"RESULT.json").stat().st_size,
 "result_sha256":hashlib.sha256((OUT/"RESULT.json").read_bytes()).hexdigest(),"frames":frame_count,
 "captures":capture_count,"events":event_count,"index_bytes":len(finish_raw),"wall_seconds":time.monotonic()-START}))
try:run()
except BaseException as error:
 if OUT.exists():
  try:write("FAILURE.json",compact({"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}))
  except BaseException:pass
 raise
