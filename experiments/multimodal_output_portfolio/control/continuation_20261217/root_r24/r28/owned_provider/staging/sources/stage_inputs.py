"""Create or verify one fixed owned-encoder staging directory; no cloud or model calls."""
import hashlib,json,os,resource,stat,sys,time
from pathlib import Path

START_CPU,START_WALL=time.process_time(),time.monotonic()
FIXED={
 "SCIENCE_SOURCES.json":(441628,"64da43c60ee84082a9c73a663e9848c068cbbe8cddc77340c14fced59cd6800f"),
 "CURRENT.f32":(3308492,"50e0be37fcb764789e86ecef3ec9b19ad720f1811e9f66751f0f1a27e41f6ee7"),
 "BANK_ORIGINALS.tar.gz":(1197506,"dc4935329d560550f84865584f2474f75160c94b5a806ea7875ad3126f861c52"),
 "QUALIFIED_COHORT.json":(153707,"4ff7d48eb71a09ca718621f283bb00796979dad2b1c5bbbba19a7f6f6ae4ecf7"),
 "ROOT_QUALIFICATION.json":(628168,"5a5d762c1d84dce0c7deef92222669047f3a0b7667971f33bd1ae386eebd607d")}
DRIVER=(28629,"7cbb6e016b0294cb69d280ef90cc17c74405490ecd051b7b7acd6b3c4ace8db5")
COPIES={
 "CURRENT.f32":"/home/qian-qi/HeptaRuntimeTasks/ndu-r3-cold-qualification-v1-00/inputs/CURRENT.f32",
 "BANK_ORIGINALS.tar.gz":"/home/qian-qi/HeptaRuntimeTasks/ndu-r3-cold-qualification-v1-00/inputs/BANK_ORIGINALS.tar.gz",
 "ROOT_QUALIFICATION.json":"/home/qian-qi/HeptaRuntimeTasks/ndu-r3-cold-qualification-v1-00/inputs/WARM_RECEIPT.json"}
CURRENT={
 "/home/qian-qi/.local/bin/hepta-compute":(461,"53c8c160584a8202dcafc38a26d29cdc1ecb10c1948398d2edd0bb4280a9062a"),
 "/home/qian-qi/.hepta-kaggle-adoption-releases/v20-private-owned-encoder-v1/colab_private_owned_encoder.py":(149178,"fa49986624c5ebe344a9c3cdfacd53f25f114b78e217dde774221e7cdf171276"),
 "/home/qian-qi/.hepta-kaggle-adoption-releases/v20-private-owned-encoder-v1/resource_profiles.py":(14926,"c1ce19614cdf869abb19f77b4bede6c49fb6dffc5a859eb44a6a960065fe97fa")}
READS={}
def need(ok,message):
 if not ok:raise ValueError(message)
def check():
 need(time.process_time()-START_CPU<=12 and time.monotonic()-START_WALL<=35,"finite staging budget")
def canonical(value):
 return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode()
def pin(body):
 return dict(bytes=len(body),sha256=hashlib.sha256(body).hexdigest(),
             git_blob=hashlib.sha1(b"blob "+str(len(body)).encode()+b"\0"+body).hexdigest())
def same(before,after):
 return (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns,before.st_mode,before.st_uid,before.st_nlink)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns,after.st_mode,after.st_uid,after.st_nlink)
def ancestors(path):
 for part in (path.parent,*path.parent.parents):
  st=part.lstat()
  need(stat.S_ISDIR(st.st_mode) and not stat.S_ISLNK(st.st_mode)
       and st.st_uid in (0,os.geteuid()) and not st.st_mode&0o022,"safe source parents")
def whole(path,expected,private=False,remember=True):
 check();path=Path(path);ancestors(path)
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  before=os.fstat(fd)
  need(stat.S_ISREG(before.st_mode) and before.st_uid==os.geteuid() and before.st_nlink==1
       and 0<=before.st_size<=4194304 and not before.st_mode&0o022,"single owned complete file")
  if private:need(stat.S_IMODE(before.st_mode)==0o600,"private mode0600")
  with os.fdopen(fd,"rb",closefd=False) as handle:body=handle.read(4194305)
  after=os.fstat(fd)
  need(len(body)==before.st_size and same(before,after) and same(before,path.lstat()),"stable full bytes")
 finally:os.close(fd)
 p=pin(body)
 need(all(p[k]==v for k,v in expected.items() if k in p),"exact source bytes")
 if remember:READS[str(path)]=p
 return body
def create(path,body):
 check();path=Path(path);ancestors(path)
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  view=memoryview(body)
  while view:
   n=os.write(fd,view);need(n>0,"whole create");view=view[n:]
  os.fsync(fd)
 finally:os.close(fd)
 need(whole(path,pin(body),True,False)==body,"complete created readback")
 return dict(path=str(path),**pin(body))
def main():
 need(sys.flags.isolated and sys.dont_write_bytecode and sys.platform=="linux" and os.geteuid()!=0,"isolated nonroot Linux")
 os.umask(0o077)
 for kind,bound in ((resource.RLIMIT_CPU,(15,16)),(resource.RLIMIT_AS,(256<<20,256<<20)),(resource.RLIMIT_FSIZE,(4<<20,4<<20)),(resource.RLIMIT_NOFILE,(64,64)),(resource.RLIMIT_CORE,(0,0))):
  a,b=resource.getrlimit(kind);cap=lambda old,new:new if old==resource.RLIM_INFINITY else min(old,new)
  b=cap(b,bound[1]);resource.setrlimit(kind,(min(cap(a,bound[0]),b),b))
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 if os.nice(0)<15:os.nice(15-os.nice(0))
 raw=sys.stdin.buffer.read((1<<20)+1)
 need(len(sys.argv)==2 and 0<len(raw)<=1<<20 and hashlib.sha256(raw).hexdigest()==sys.argv[1],"whole finite input")
 cfg=json.loads(raw)
 need(set(cfg)=={"schema","index","packet","installation","files"} and cfg["schema"]=="hepta.owned-encoder.science-staging.v2"
      and type(cfg["index"]) is int and cfg["index"] in (0,1),"fixed staging scope")
 index=cfg["index"];task="ndu-encoder-owned-credit-v1-"+str(index).zfill(2)
 root=Path("/home/qian-qi/HeptaRuntimeTasks")/task;packet=cfg["packet"]
 need(packet["schema"]=="hepta.encoder-owned-shard-packet.v1" and packet["host_staging_root"]==str(root)
      and packet["source"]["path"]==str(root/"encoder_credit_shard.py")
      and (packet["source"]["bytes"],packet["source"]["sha256"])==DRIVER,"fixed complete packet")
 installed=cfg["installation"]
 need(set(installed)=={"path","bytes","sha256","git_blob"} and installed["path"]=="/home/qian-qi/HeptaRuntimeTasks/ndu-owned-encoder-normal-install-v1/INSTALL_RESULT.json","real installation location")
 installraw=whole(installed["path"],installed,True);installation=json.loads(installraw)
 need(pin(installraw)==packet["installationPin"] and installation["passed"] is True
      and installation["normal_registration_changed"] is True
      and installation["normal_source_closure"]["git_blob"]=="3277391c60d6e762596e4fb0dfa59ed2295316a2","actual complete installation binding")
 for path,(size,digest) in CURRENT.items():whole(path,{"bytes":size,"sha256":digest})
 request=packet["requestText"].encode();manifest=packet["manifestText"].encode()
 need(pin(request)==packet["requestPin"] and pin(manifest)==packet["manifestPin"],"whole metadata")
 req=json.loads(request);decl=json.loads(manifest)
 need(req["task_id"]==task and req["shard_index"]==index and req["account"]=="qiqian"
      and req["new_registration_sha256"]==installed["sha256"],"new same-account shard identity")
 expected={**FIXED,"ENCODER_REQUEST.json":(len(request),hashlib.sha256(request).hexdigest())}
 need(set(packet["input_pins"])==set(expected),"exact six private files")
 for name,(size,digest) in expected.items():
  p=packet["input_pins"][name];need((p["bytes"],p["sha256"])==(size,digest),"fixed full private identity")
 rows=[dict(name=name,path=str(root/"inputs"/name),bytes=size,sha256=digest) for name,(size,digest) in expected.items()]
 need(decl["schema"]=="hepta-private-input-manifest-v1" and decl["owning_task"]==task and decl["is_private"] is True
      and decl["total_bytes"]==sum(size for size,_ in expected.values())==packet["input_total_bytes"]
      and sorted(decl["files"],key=lambda r:r["name"])==sorted(rows,key=lambda r:r["name"]),"complete exact declaration")
 ancestors(root)
 need(not root.exists() and not root.is_symlink(),"fresh task staging root")
 need(type(cfg["files"]) is dict and set(cfg["files"])=={"SCIENCE_SOURCES.json","QUALIFIED_COHORT.json","encoder_credit_shard.py"},"three complete frozen UTF8 originals")
 bodies={name:whole(path,{"bytes":FIXED[name][0],"sha256":FIXED[name][1]},True) for name,path in COPIES.items()}
 for name in ("SCIENCE_SOURCES.json","QUALIFIED_COHORT.json"):
  need(type(cfg["files"][name]) is str,"complete original text")
  body=cfg["files"][name].encode("utf-8");need((len(body),hashlib.sha256(body).hexdigest())==FIXED[name],"whole Git original, no reserialization")
  bodies[name]=body
 need(type(cfg["files"]["encoder_credit_shard.py"]) is str,"complete driver original")
 source=cfg["files"]["encoder_credit_shard.py"].encode("utf-8")
 need((len(source),hashlib.sha256(source).hexdigest())==DRIVER,"exact unchanged driver")
 compile(source,str(root/"encoder_credit_shard.py"),"exec",dont_inherit=True)
 bodies["ENCODER_REQUEST.json"]=request
 need(set(bodies)==set(expected),"all six original private files")
 root.mkdir(mode=0o700);(root/"inputs").mkdir(mode=0o700)
 files=[create(root/"inputs"/name,bodies[name]) for name in expected]
 driver_record=create(root/"encoder_credit_shard.py",source)
 manifest_record=create(root/"PRIVATE_INPUTS.json",manifest)
 need({p.name for p in (root/"inputs").iterdir()}==set(expected)
      and {p.name for p in root.iterdir()}=={"inputs","encoder_credit_shard.py","PRIVATE_INPUTS.json"},"exact fresh staging namespace")
 for row in files+[driver_record,manifest_record]:
  whole(row["path"],{k:row[k] for k in ("bytes","sha256","git_blob")},True)
 result=dict(schema="hepta.owned-encoder.staging-complete.v2",passed=True,task=task,
     private_files=files,private_total_bytes=decl["total_bytes"],driver=driver_record,
     manifest=manifest_record,source_syntax_compiled=1,
     native_original_source_paths=COPIES,exact_Git_original_inputs=["SCIENCE_SOURCES.json","QUALIFIED_COHORT.json"],
     no_original_JSON_reserialization=True,no_new_gzip_or_model_execution=True)
 post=[]
 for path,p in list(READS.items()):
  whole(path,p,False,False);post.append(dict(path=path,**p))
 result.update(original_sources_and_inputs_complete_postimages=post,model_calls=0,cloud_calls=0,
    preparation_or_science_started=False,wall_seconds=time.monotonic()-START_WALL,cpu_seconds=time.process_time()-START_CPU)
 check()
 result["report"]=create(root/"STAGED.json",canonical(result))
 print(json.dumps(result,sort_keys=True),flush=True);check()
 return 0
if __name__=="__main__":
 try:code=main()
 except BaseException as exc:
  print(json.dumps(dict(schema="hepta.owned-encoder.staging-failure.v1",passed=False,
       error_type=type(exc).__name__,error=str(exc)[:2048],partial_directory_may_exist=True,
       automatic_retry=False,model_calls=0,cloud_calls=0),sort_keys=True),flush=True);code=1
 raise SystemExit(code)
