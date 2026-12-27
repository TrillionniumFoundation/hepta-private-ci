import hashlib,json,os,resource,stat,sys,time,types
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(30,30))
resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216))
os.umask(0o077)
raw=sys.stdin.buffer.read(1048577)
def need(ok,code):
 if not ok: raise ValueError(code)
def pin(x): return {"bytes":len(x),"sha256":hashlib.sha256(x).hexdigest()}
def meta(s): return [str(s.st_dev),str(s.st_ino),str(s.st_mode),str(s.st_size),str(s.st_mtime_ns),str(s.st_ctime_ns)]
need(len(raw)<=1048576 and hashlib.sha256(raw).hexdigest()=="215f35999abb259b4e5ff9329b851f92f7a0d431da7ba3566365de4c0ceff8f9","fixed_guarded_owner_prepare")
b=json.loads(raw);need(b["schema"]=="hepta.guarded-actor-lifecycle.prepare.v1" and len(b["source_files"])==11,"source_pack")
root=Path(b["destination"]);need(root.parent.resolve(strict=True)==root.parent and not root.exists() and not root.is_symlink(),"fresh_canonical_root")
def read(path,expected):
 need(path.resolve(strict=True)==path,"canonical_read")
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  a=os.fstat(fd);need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size==expected["bytes"] and a.st_size<=16777216,"fixed_regular_input")
  pieces=[];size=0
  while True:
   piece=os.read(fd,65536);size+=len(piece);need(size<=16777216,"read_cap")
   if not piece: break
   pieces.append(piece)
  z=os.fstat(fd);named=os.stat(path,follow_symlinks=False)
  need(meta(a)==meta(z)==meta(named),"stable_input");body=b"".join(pieces);need(pin(body)==expected,"exact_full_pin")
  return body,meta(z)
 finally: os.close(fd)
sources={};source_pins={}
for item in b["source_files"]:
 n=item["name"];need(Path(n).name==n and n not in sources,"unique_flat_source")
 body=item["content"].encode("utf-8");expected={"bytes":item["bytes"],"sha256":item["sha256"]};need(pin(body)==expected,"source_pin");sources[n]=body;source_pins[n]=expected
freeze=json.loads(sources["SOURCE_FREEZE.json"])
need(freeze["root"]==str(root) and set(freeze["files"])==set(sources)-{"SOURCE_FREEZE.json"} and all(freeze["files"][n]==source_pins[n] for n in freeze["files"]),"complete_source_freeze")
compiled=0
for n,body in sources.items():
 if n.endswith(".py"): compile(body,n,"exec",dont_inherit=True,optimize=0);compiled+=1
need(compiled==9,"nine_python_sources")
codec=types.ModuleType("guarded_owner_prepare_frames");sys.modules[codec.__name__]=codec
exec(compile(sources["task_cpu600_frames.py"],"task_cpu600_frames.py","exec",dont_inherit=True,optimize=0),codec.__dict__)
started=time.monotonic();decoded={};observed={}
def tick(): need(time.monotonic()-started<=25,"decode_deadline")
for name,spec in b["physical"].items():
 body,identity=read(Path(spec["path"]),spec["pin"]);observed[name]=identity
 got=codec.decode_archive(body,spec["members"],(8<<20)+1,(16<<20)+1,tick,{})
 need(not set(decoded)&set(got),"distinct_actual_members");decoded.update(got)
capture=b["capture_template"];need(len(decoded)==len(capture["files"])==46,"actual_46")
for item in capture["files"]:
 body=decoded[item["name"]];need(pin(body)=={"bytes":item["bytes"],"sha256":item["sha256"]},"logical_pin")
 item["content"]=body.decode("utf-8")
captured=json.dumps(capture,ensure_ascii=False,separators=(",",":")).encode("utf-8")
need(pin(captured)==b["capture_pin"],"exact_Root_capture_bytes")
root.mkdir(mode=0o700);source_root=root/"source_v1";source_root.mkdir(mode=0o700)
def write(path,body):
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  pos=0
  while pos<len(body):
   count=os.write(fd,body[pos:pos+65536]);need(count>0,"positive_write");pos+=count
  os.fsync(fd)
 finally: os.close(fd)
 full,identity=read(path,pin(body));need(full==body,"complete_output_readback")
 return {"pin":pin(full),"metadata":identity}
written={n:write(source_root/n,body) for n,body in sorted(sources.items())}
capture_written=write(root/"guarded_actor_capture.json",captured)
need(set(p.name for p in source_root.iterdir())==set(sources),"exact11_source_namespace")
for name,spec in b["physical"].items():
 _,identity=read(Path(spec["path"]),spec["pin"]);need(identity==observed[name],"original_actual_frames_unchanged")
for directory in (source_root,root,root.parent):
 fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
 try: os.fsync(fd)
 finally: os.close(fd)
print(json.dumps({"schema":"hepta.guarded-actor-lifecycle.prepare-result.v1","complete":True,"root":str(root),"files":written,"capture":capture_written,"original_frame_metadata":observed,"python_sources_compiled":compiled,"codec_imports":1,"model_imports":0,"gradient_calls":0,"Reader_calls":0,"owner_calls":0},sort_keys=True,separators=(",",":")),flush=True)
