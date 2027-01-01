import hashlib,json,os,pathlib,resource,signal,stat,sys,time,zipfile
START=time.monotonic()
def stop(*a): raise TimeoutError("saved_metadata_audit_deadline")
signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
signal.setitimer(signal.ITIMER_REAL,50)
resource.setrlimit(resource.RLIMIT_CPU,(30,31));resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
ZIP=pathlib.Path("/home/qian-qi/.local/state/hepta-compute/jobs/2aae11c5810b96e8c8d276681417745ef085e4783312bed91746f03b8ff5be14/outputs/artifacts/DEC9_CURRENT_SOURCE_COMPLETE.zip")
LOG=pathlib.Path("/home/qian-qi/.local/state/hepta-compute/jobs/2aae11c5810b96e8c8d276681417745ef085e4783312bed91746f03b8ff5be14/outputs/logs/stdout.log")
def desc(p,expected_n,expected_h):
 s=p.lstat();assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size==expected_n
 h=hashlib.sha256()
 with p.open("rb") as f:
  while True:
   b=f.read(1048576)
   if not b:break
   h.update(b)
 assert h.hexdigest()==expected_h
 t=p.lstat();assert (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)==(t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns)
 return {"bytes":s.st_size,"sha256":h.hexdigest(),"mtime_ns":s.st_mtime_ns}
zd=desc(ZIP,17147815,"a554fcdd591bf27be0f884bca8f303e4731056f48a8a983197b6b1acc29b7a28")
ld=desc(LOG,508,"f99874ee4366600883c31ba78b573692d3e9b30d65cdf605179597a8a672b36f")
index=[];texts={};text_bytes=0;json_summaries=[];events=[]
with zipfile.ZipFile(ZIP) as z:
 infos=z.infolist();assert 1<=len(infos)<=4096
 assert len({i.filename for i in infos})==len(infos)
 assert sum(i.file_size for i in infos)<=268435456
 for i in infos:
  assert not i.flag_bits&1
  assert i.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED)
  h=hashlib.sha256();pieces=[];capture=(i.filename.lower().endswith((".json",".jsonl",".log",".stdout",".stderr")) and i.file_size<=524288)
  with z.open(i) as f:
   n=0
   while True:
    b=f.read(65536)
    if not b:break
    n+=len(b);h.update(b)
    if capture:pieces.append(b)
  assert n==i.file_size
  index.append({"path":i.filename,"bytes":n,"compressed_bytes":i.compress_size,"crc32":format(i.CRC,"08x"),"sha256":h.hexdigest()})
  if capture:
   raw=b"".join(pieces);base=pathlib.PurePosixPath(i.filename).name
   if i.filename.endswith(".json"):
    obj=json.loads(raw)
    item={"path":i.filename,"keys":list(obj) if isinstance(obj,dict) else None}
    if isinstance(obj,dict):
     for k in ("schema","status","exit_code","phase","error","failure","counts","actual_counts","completed_counts","case_count","fixed_state_slots"):
      if k in obj:item[k]=obj[k]
    json_summaries.append(item)
   if (base.upper().find("TERMINAL")>=0 or base.upper().find("FAILURE")>=0 or
       base in ("RESULT.json","PARTIAL_RESULT.json","CLOUD_EXPORT.json","SCIENTIFIC_GATE.json","EVENTS.jsonl","worker.stdout","worker.stderr")):
    if text_bytes+len(raw)<=1048576:
     texts[i.filename]=raw.decode("utf8");text_bytes+=len(raw)
    else:texts[i.filename]={"omitted":"one MiB text capture cap","bytes":len(raw)}
 assert all(not x in sys.modules for x in ("numpy","torch","scipy","torchvision"))
out={"schema":"hepta.dec9.saved-only-archive-observation.v1","status":"completed_metadata_only","zip":zd,"provider_stdout":dict(ld,text=LOG.read_text()),"zip_members":len(index),"zip_uncompressed_bytes":sum(x["bytes"] for x in index),"all_members_crc_and_sha_verified":True,"members":index,"json_summaries":json_summaries,"selected_saved_text":texts,"array_decodes":0,"model_calls":0,"fit_calls":0,"RNG_calls":0,"archive_extractions":0,"writes_to_input":0,"elapsed_prefix_s":time.monotonic()-START}
encoded=json.dumps(out,sort_keys=True);assert len(encoded.encode())<=2097152
print(encoded,flush=True)
signal.setitimer(signal.ITIMER_REAL,0)
