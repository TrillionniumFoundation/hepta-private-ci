import hashlib,json,os,resource,stat,sys,time,traceback
from pathlib import Path
START=time.monotonic();CPU=time.process_time()
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-anchored-report-pages-v1")
SHA="3a08b44daa1f2df59b2be553c2a8b9c79a60387ab5089da0b06eef2cd991155b"
created=False;records=[]
def need(ok,msg):
 if not ok:raise ValueError(msg)
def clock():
 need(time.monotonic()-START<55 and time.process_time()-CPU<15,"bounded original-byte transport")
def pin(raw):
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
def read(path,want):
 clock();need(path.resolve(strict=True)==path,"canonical original path")
 with path.open("rb") as f:
  s=os.fstat(f.fileno());need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size==want["bytes"] and s.st_size<=8388608,"ordinary bounded original")
  raw=f.read(s.st_size+1);t=os.fstat(f.fileno())
 need((s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns,t.st_ctime_ns),"stable read")
 got=pin(raw);need(all(got[k]==v for k,v in want.items() if k in got),"complete original identity")
 return raw,got
def write(path,body):
 clock()
 with path.open("xb") as f:f.write(body);f.flush();os.fsync(f.fileno())
 back,p=read(path,pin(body));need(back==body,"complete raw postimage")
 return p
try:
 os.umask(0o077);resource.setrlimit(resource.RLIMIT_CPU,(15,16));resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
 raw=sys.stdin.buffer.read(65537);need(len(raw)<=65536 and hashlib.sha256(raw).hexdigest()==SHA,"fixed complete envelope")
 cfg=json.loads(raw);need(cfg["schema"]=="ROOT-raw-report-pages.v1" and cfg["root"]==str(ROOT) and cfg["source_root"]=="/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-anchored-feedback-v1/actual_one","fixed roots")
 need(len(cfg["files"])==15 and sum(f["bytes"] for f in cfg["files"])==6936807 and cfg["chunk_bytes"]==48000,"exact source byte cohort")
 src=Path(cfg["source_root"]);mraw,mpin=read(src/"ARTIFACT_MANIFEST.json",cfg["manifest"]);m=json.loads(mraw)
 need(m["fixed_menu_completed"] is True and m["publication_complete"] is True,"normal original manifest")
 known={f["name"]:f for f in m["files"]}
 for item in cfg["files"]:need(known[item["name"]]==item and item["name"].endswith(".json") and ".." not in Path(item["name"]).parts and not item["name"].startswith("/"),"exact report identity")
 ROOT.mkdir(mode=0o700,exist_ok=False);created=True
 part_count=0
 for item in cfg["files"]:
  body,identity=read(src/item["name"],item);need(body.isascii(),"original ASCII report; no JSON rewriting")
  parts=[]
  for offset in range(0,len(body),48000):
   text=body[offset:offset+48000];name="p%04d.txt"%part_count;part_count+=1
   p=write(ROOT/name,text);parts.append({"name":name,"offset":offset,"bytes":p["bytes"],"sha256":p["sha256"],"json_encoded_bytes":len(json.dumps(text.decode("ascii")).encode("ascii"))})
  need(sum(x["bytes"] for x in parts)==len(body),"whole raw original coverage")
  records.append({"name":item["name"],**identity,"parts":parts})
 out={"schema":"ROOT-raw-report-pages-result.v1","normal":True,"root":str(ROOT),"source_root":str(src),"manifest":mpin,"files":records,"parts":part_count,"source_bytes":6936807,"project_imports":0,"scientific_calls":0,"cpu_seconds":time.process_time()-CPU,"wall_seconds":time.monotonic()-START}
 data=(json.dumps(out,sort_keys=True,separators=(",",":"))+"\n").encode("ascii");need(len(data)<=65536,"index full read cap")
 result=write(ROOT/"INDEX.json",data)
 fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
 print(json.dumps({"normal":True,"index":result,"parts":part_count,"source_bytes":6936807},sort_keys=True),flush=True)
except Exception as error:
 out={"normal":False,"error_type":type(error).__name__,"reason":str(error),"completed_originals":records,"created_root":created,"traceback":traceback.format_exc(limit=6),"scientific_calls":0,"no_automatic_replay":True}
 if created:
  try:write(ROOT/"FAILURE.json",(json.dumps(out,sort_keys=True,separators=(",",":"))+"\n").encode("ascii"))
  except Exception as e:out["publication_error"]=str(e)
 print(json.dumps(out,sort_keys=True),file=sys.stderr,flush=True);raise SystemExit(1)
