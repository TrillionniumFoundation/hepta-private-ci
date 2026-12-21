import hashlib,json,os,resource,sys,time,traceback
from pathlib import Path
sys.dont_write_bytecode=True
wall=time.monotonic();cpu=time.process_time()
task=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-anchored-feedback-functional-v1")
expected=("anchored_feedback.py","test_anchored_feedback.py","run_functional.py","FUNCTIONAL_INPUT.json")
created=[];root_created=False
def pin(b):
 return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
def need(ok,msg):
 if not ok: raise ValueError(msg)
def write_new(path,raw):
 with path.open("xb") as f:
  f.write(raw);f.flush();os.fsync(f.fileno())
 os.chmod(path,0o600)
 need(path.stat().st_nlink==1 and not path.is_symlink(),"ordinary new inode")
 need(path.read_bytes()==raw,"complete new postimage")
def durable_dir(path):
 fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
 try: os.fsync(fd)
 finally: os.close(fd)
try:
 raw=sys.stdin.buffer.read(262145)
 need(len(raw)<=262144,"bounded stage envelope")
 data=json.loads(raw)
 need(data["schema"]=="ROOT-anchored-functional-inert-stage.v1" and data["root"]==str(task),"fixed new task")
 need(data["module_execution"] is False and data["science_execution"] is False,"inert stage only")
 need(tuple(row["name"] for row in data["files"])==expected,"exact four names")
 checked=[]
 for row in data["files"]:
  content=row["text"].encode("utf-8")
  need(len(content)<=65536 and pin(content)==row["pin"],"full supplied artifact identity")
  checked.append((row["name"],content,row["pin"]))
 need(task.parent.is_dir() and not task.parent.is_symlink(),"existing task parent")
 for ancestor in task.parents:
  need(not ancestor.is_symlink(),"no symlink ancestor")
 task.mkdir(mode=0o700,exist_ok=False);root_created=True
 inputs=task/"inputs";inputs.mkdir(mode=0o700,exist_ok=False)
 for name,content,identity in checked:
  path=inputs/name;write_new(path,content);st=path.stat()
  created.append({"name":name,**identity,"path":str(path),"normal_complete_readback":True,"nlink":st.st_nlink,"mode":oct(st.st_mode&0o777)})
 durable_dir(inputs)
 record={"schema":"ROOT-anchored-functional-inert-stage-result.v1","normal":True,"root":str(task),"envelope":pin(raw),"files":created,"staged_files":len(created),"staged_bytes":sum(x["bytes"] for x in created),"module_imports":0,"scientific_calls":0,"cpu_seconds":time.process_time()-cpu,"wall_seconds":time.monotonic()-wall}
 result=(json.dumps(record,sort_keys=True,separators=(",",":"))+"\n").encode()
 write_new(task/"SOURCE_STAGE_RESULT.json",result);durable_dir(task)
 print(json.dumps({"normal":True,"record":pin(result),"files":len(created),"bytes":record["staged_bytes"]},sort_keys=True,separators=(",",":")))
except Exception as exc:
 failure={"schema":"ROOT-anchored-functional-inert-stage-failure.v1","normal":False,"error_type":type(exc).__name__,"reason":str(exc),"created_files":created,"module_imports":0,"scientific_calls":0,"traceback":traceback.format_exc(limit=5),"no_automatic_replay":True}
 failure_raw=(json.dumps(failure,sort_keys=True,separators=(",",":"))+"\n").encode()
 if root_created:
  try:write_new(task/"SOURCE_STAGE_FAILURE.json",failure_raw);durable_dir(task)
  except Exception as other:failure["publication_error"]=str(other)
 print(json.dumps(failure,sort_keys=True,separators=(",",":")),file=sys.stderr)
 raise SystemExit(1)
