import ast,hashlib,json,os,pathlib,sys,time,traceback
started=time.monotonic()
root=pathlib.Path("/home/qian-qi/work/ndu-natural400-core-composed-29c21622-20261225-v3")
raw=sys.stdin.buffer.read(262145)
if len(raw)>262144 or hashlib.sha256(raw).hexdigest()!="ce459ba8196c8c4da50ef0efe13c4b3d3e2eecd502050f0a4edcec12ae8a2e20":
    raise ValueError("Exact bounded source packet")
os.umask(0o077);root.mkdir(parents=True,exist_ok=False)
def save(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        at=0
        while at<len(data):
            n=os.write(fd,memoryview(data)[at:])
            if n<=0:raise OSError("Short static write")
            at+=n
        os.fsync(fd)
    finally:os.close(fd)
    if path.read_bytes()!=data:raise OSError("Static readback differs")
def rec(data):return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
save(root/"SOURCE_PACKET.original.json",raw)
packet=json.loads(raw);rows={};parsed=[];error=None
try:
    if packet["source_only"] is not True or packet["numerical_execution"] is not False:
        raise ValueError("Source-only core revision")
    if set(packet["files"])!=set(packet["manifest"]):raise ValueError("Complete core source map")
    for name,text in packet["files"].items():
        if "/" in name or not name.endswith(".py"):raise ValueError("Flat Python source")
        data=text.encode()
        if rec(data)!=packet["manifest"][name]:raise ValueError("Source identity differs")
        save(root/"source"/name,data);rows["source/"+name]=rec(data)
        tree=ast.parse(text,filename=name)
        compile(tree,name,"exec",dont_inherit=True,optimize=0);parsed.append(name)
    for key,name in (("contract","CONTRACT.json"),("dependencies","DEPENDENCIES.json"),("manifest","MANIFEST.json")):
        data=(json.dumps(packet[key],indent=2)+"\n").encode()
        save(root/"source"/name,data);rows["source/"+name]=rec(data)
    for name,text in packet["metadata_files"].items():
        if "/" in name:raise ValueError("Flat metadata")
        data=text.encode();save(root/"metadata"/name,data);rows["metadata/"+name]=rec(data)
    if any(n=="numpy" or n.startswith("numpy.") or n=="natural400_core" for n in sys.modules):
        raise ValueError("Unexpected scientific import")
except BaseException as e:
    error={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
    save(root/"STATIC_FAILURE.json",(json.dumps(error,indent=2)+"\n").encode())
result={"schema":"hepta.natural400.core-composed-static.v3","passed":error is None,
    "packet":rec(raw),"files":rows,"python_ast_compile_only":parsed,
    "scientific_imports":0,"numeric_qualification_calls":0,"model_calls":0,
    "dependency_imports_not_attempted":True,"runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
    "wall_seconds":time.monotonic()-started,"error":error}
save(root/"STATIC_PREPARATION.json",(json.dumps(result,sort_keys=True,indent=2)+"\n").encode())
print(json.dumps({"passed":result["passed"],"files":len(rows),"compiled_without_execution":len(parsed),
    "scientific_calls":0,"wall_seconds":result["wall_seconds"]},sort_keys=True))
sys.exit(0 if error is None else 1)
