import hashlib,json,os,resource,signal,stat,sys,time
START=time.monotonic()
CPU=time.process_time()
ROOT="/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-anchored-feedback-round2-v1"
PYTHON="/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python"
os.umask(0o077)
resource.setrlimit(resource.RLIMIT_CPU,(15,16))
resource.setrlimit(resource.RLIMIT_FSIZE,(131072,131072))
signal.alarm(40)
raw=sys.stdin.buffer.read(1048577)
assert len(raw)<=1048576 and len(sys.argv)==2
assert hashlib.sha256(raw).hexdigest()==sys.argv[1]
obj=json.loads(raw)
assert obj["schema"]=="ROOT-exclusive-byte-stage-round2.v1" and obj["task_root"]==ROOT
assert os.path.realpath(os.path.dirname(ROOT))==os.path.dirname(ROOT)
assert not os.path.lexists(ROOT),"exclusive new task already exists; do not replay"
files=obj["files"]; refs=obj["read_only_pins"]
assert len(files)==15 and sum(x["bytes"] for x in files)==437279
assert len(refs)==29 and len({r["path"] for r in refs})==29
assert sum(r["bytes"] for r in refs)<=64*1024*1024
assert len({x["name"] for x in files})==15
def pin(data):
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(data)).encode("ascii")+b"\0"+data).hexdigest()}
def validate(data,expected):
    result=pin(data)
    for field in ("bytes","sha256"):
        assert result[field]==expected[field],(field,expected.get("name",expected.get("path")))
    if "git_blob" in expected: assert result["git_blob"]==expected["git_blob"]
    return result
def read_exact(path,expected,interpreter=False):
    assert os.path.isabs(path) and not path.startswith(ROOT+"/")
    assert 0<=expected["bytes"]<=8388608
    actual=os.path.realpath(path)
    if interpreter:
        assert path==PYTHON
    else:
        assert actual==path
    fd=os.open(actual,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        assert stat.S_ISREG(before.st_mode) and before.st_size==expected["bytes"]
        if not interpreter: assert before.st_nlink==1
        with os.fdopen(fd,"rb",closefd=False) as handle: data=handle.read(expected["bytes"]+1)
        after=os.fstat(fd)
        assert (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns)
        return data,validate(data,expected),actual
    finally: os.close(fd)
prepared=[]
for item in files:
    name=item["name"]
    assert name=="INPUT.json" or (name.startswith("source/") and name.count("/")==1 and name.endswith(".py"))
    assert ".." not in name and item["bytes"]<=131072
    assert ("content" in item)^("origin_path" in item)
    if "content" in item: data=item["content"].encode("utf-8")
    else:
        assert item["origin_path"]=="/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-anchored-feedback-v1/"+name
        data,_,_=read_exact(item["origin_path"],item)
    validate(data,item)
    prepared.append((item,data))
inp=json.loads(next(data for item,data in prepared if item["name"]=="INPUT.json"))
assert inp["task_root"]==ROOT and inp["science_output"]==ROOT+"/actual_one"
assert len(inp["sources"])==14
for item,data in prepared:
    if item["name"]!="INPUT.json":
        source=inp["sources"][item["name"].split("/")[1]]
        assert source["path"]==ROOT+"/"+item["name"]
        validate(data,source)
derived={}
def walk(value):
    if isinstance(value,dict):
        if all(k in value for k in ("path","bytes","sha256")) and not value["path"].startswith(ROOT+"/"):
            p=value["path"]; val={k:value[k] for k in ("bytes","sha256")}
            if p in derived: assert derived[p]==val
            derived[p]=val
        for child in value.values(): walk(child)
    elif isinstance(value,list):
        for child in value: walk(child)
walk(inp)
assert derived=={r["path"]:{k:r[k] for k in ("bytes","sha256")} for r in refs}
reference_receipts=[]
for r in refs:
    data,p,actual=read_exact(r["path"],r,r["path"]==PYTHON)
    reference_receipts.append({"path":r["path"],"resolved_path":actual,**p})
    del data
os.mkdir(ROOT,0o700)
os.mkdir(ROOT+"/source",0o700)
os.mkdir(ROOT+"/tmp",0o700)
receipts=[]
for item,data in prepared:
    dest=ROOT+"/"+item["name"]
    with open(dest,"xb") as handle:
        handle.write(data);handle.flush();os.fsync(handle.fileno())
    with open(dest,"rb") as handle: back=handle.read(131073)
    assert back==data
    receipts.append({"name":item["name"],"path":dest,**validate(back,item)})
assert not os.path.lexists(ROOT+"/actual_one")
result={"schema":"ROOT-round2-exclusive-byte-stage-result.v1","state":"NORMAL_BYTE_STAGE_ONLY","task_root":ROOT,"envelope_sha256":sys.argv[1],"stage_file_count":len(receipts),"stage_payload_bytes":sum(x["bytes"] for x in receipts),"files":receipts,"read_only_count":len(reference_receipts),"read_only_bytes":sum(x["bytes"] for x in reference_receipts),"read_only_references":reference_receipts,"actual_one_absent":True,"source_imports":0,"models":0,"codecs":0,"gradients":0,"solvers":0,"science":0,"wall_seconds":time.monotonic()-START,"cpu_seconds":time.process_time()-CPU}
out=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
assert len(out)<=65536
with open(ROOT+"/ROOT_STAGE_RESULT.json","xb") as handle: handle.write(out);handle.flush();os.fsync(handle.fileno())
for directory in (ROOT+"/source",ROOT):
    fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
print(json.dumps({"state":result["state"],"files":len(receipts),"stage_payload_bytes":result["stage_payload_bytes"],"read_only_count":len(reference_receipts),"result":pin(out)},sort_keys=True),flush=True)
