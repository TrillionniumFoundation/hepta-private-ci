import hashlib,json,os,stat,sys
from pathlib import Path
os.umask(0o077)
raw=sys.stdin.buffer.read(131073)
assert len(sys.argv)==2 and 0<len(raw)<=131072 and hashlib.sha256(raw).hexdigest()==sys.argv[1]
p=json.loads(raw)
root=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-encoder-colab-environment-observation-v1")
assert p["root"]==str(root) and p["task_id"]=="ndu-encoder-colab-environment-v1"
assert os.geteuid()!=0 and os.getuid()==os.geteuid()
assert [f["name"] for f in p["create_only_files"]]==["observe_environment.py","ENVIRONMENT_REQUEST.json","PRIVATE_INPUTS.json"]
for parent in root.parents:
    st=parent.lstat()
    assert stat.S_ISDIR(st.st_mode) and not stat.S_ISLNK(st.st_mode)
rows=[]
for f in p["create_only_files"]:
    b=f["text"].encode("utf-8")
    assert len(b)==f["bytes"] and hashlib.sha256(b).hexdigest()==f["sha256"]
    assert hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==f["git_blob"]
compile(p["create_only_files"][0]["text"],str(root/"observe_environment.py"),"exec")
os.mkdir(root,0o700)
rst=root.lstat()
assert stat.S_IMODE(rst.st_mode)==0o700 and rst.st_uid==os.geteuid()
for f in p["create_only_files"]:
    path=root/f["name"];b=f["text"].encode("utf-8")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as s:s.write(b);s.flush();os.fsync(s.fileno())
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as s:
        before=os.fstat(s.fileno());body=s.read(len(b)+1);after=os.fstat(s.fileno())
    last=path.lstat()
    attrs=("st_dev","st_ino","st_size","st_mode","st_uid","st_nlink","st_mtime_ns","st_ctime_ns")
    assert body==b and before.st_uid==os.geteuid() and stat.S_IMODE(before.st_mode)==0o600 and before.st_nlink==1
    assert all(getattr(before,k)==getattr(after,k)==getattr(last,k) for k in attrs)
    rows.append({"path":str(path),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":f["git_blob"],"mode":stat.S_IMODE(before.st_mode)})
print(json.dumps({"schema":"hepta.encoder.environment.actual-stage.v1","root":str(root),"files":rows,"source_compile_only":True,"source_executed":False,"model_calls":0,"private600_installed":False},sort_keys=True,separators=(",",":")),flush=True)
