import ast,hashlib,json,os,platform,sys,time,traceback,zipfile
from pathlib import Path
t=time.monotonic()
raw=sys.stdin.buffer.read()
packet=json.loads(raw)
root=Path("/home/qian-qi/work/ndu-natural400-text-single-pilot-29c21622-20261226-v1")
if json.loads(packet["executor_files"]["PLAN_FIXED.json"])["owned_work_root"]!=str(root):raise ValueError("Fixed owned root")
if hashlib.sha256(raw).hexdigest()!="89a73ead71208464f440b19d69149b9fdf480f9d0c7888a4c7a040771c30cf8c":raise ValueError("Fixed packet")
os.umask(0o077)
root.mkdir(exist_ok=False)
def record(p):
    v=p.read_bytes()
    return {"bytes":len(v),"sha256":hashlib.sha256(v).hexdigest()}
def write(p,v):
    p.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    try:
        at=0
        while at<len(v):
            n=os.write(fd,v[at:])
            if not 0<n<=len(v)-at:raise OSError("Invalid short write")
            at+=n
        os.fsync(fd)
    finally:os.close(fd)
    if p.read_bytes()!=v:raise OSError("Readback differs")
def jwrite(p,v):write(p,(json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode())
state={"schema":"natural400.fixed-text-real8.static-preparation.v1","passed":False,
       "runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),"python":sys.executable,
       "version":platform.python_version(),"implementation":platform.python_implementation(),
       "python_executable":record(Path(sys.executable)),"source_manifest":packet["science_manifest_sha256"],
       "executor_manifest":packet["executor_manifest_sha256"],"compiled_without_execution":[],
       "source_imports":0,"qualification_calls":0,"bank_reads":0,"model_calls":0,"error":None}
try:
    if state["python_executable"]["sha256"]!="52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41":raise ValueError("Observed Python bytes")
    write(root/"SOURCE_PACKET.original.json",raw)
    allrows={}
    for label,key,filename in (("science","science_files","SOURCE_MANIFEST.json"),("executor","executor_files","EXECUTOR_MANIFEST.json")):
        entries=packet[key]
        base=root/"frozen_source" if label=="science" else root/"frozen_source"/"execution"
        manifest=json.loads(entries[filename])
        expected=packet["science_manifest_sha256"] if label=="science" else packet["executor_manifest_sha256"]
        if hashlib.sha256(entries[filename].encode()).hexdigest()!=expected:raise ValueError("Original manifest bytes")
        if set(entries)!=set(manifest["files"])|{filename}:raise ValueError("Source membership")
        for name,text in entries.items():
            if Path(name).name!=name or type(text)is not str or name.count(".")!=1:raise ValueError("Flat source")
            p=base/name
            write(p,text.encode())
            row=record(p)
            if name!=filename and row!=manifest["files"][name]:raise ValueError("Member SHA/bytes")
            allrows[str(p.relative_to(root))]=row
            if name.endswith(".py"):
                tree=ast.parse(text,filename=str(p))
                compile(tree,str(p),"exec",dont_inherit=True)
                state["compiled_without_execution"].append({"path":str(p.relative_to(root)),**row})
            if name.endswith(".json"):json.loads(text)
    if len(state["compiled_without_execution"])!=61:raise ValueError("Fixed AST count")
    state["files"]=allrows
    state["passed"]=True
except BaseException as exc:
    state["error"]={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
finally:
    state["wall_seconds"]=time.monotonic()-t
    state["runtime_job_id_after"]=os.environ.get("HEPTA_RUNTIME_JOB_ID")
    if state["runtime_job_id_after"]!=state["runtime_job_id"]:state["passed"]=False
    jwrite(root/"STATIC_PREPARATION.json",state)
    inventory={}
    for p in sorted(root.rglob("*")):
        if p.is_file():inventory[str(p.relative_to(root))]=record(p)
    jwrite(root/"STATIC_FILE_MANIFEST.json",{"schema":"pure-source-static-inventory.v1","files":inventory})
    archive=root/"SOURCE_AND_STATIC.original.zip"
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for n in list(inventory)+["STATIC_FILE_MANIFEST.json"]:z.write(root/n,n)
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:raise OSError("Static archive CRC")
        for n,row in inventory.items():
            v=z.read(n)
            if {"bytes":len(v),"sha256":hashlib.sha256(v).hexdigest()}!=row:raise OSError("Archive raw bytes")
    handoff={"schema":"natural400.fixed-text-real8.static-handoff.v1","passed":state["passed"],
      "root":str(root),"source_manifest":packet["science_manifest_sha256"],
      "executor_manifest":packet["executor_manifest_sha256"],"static_preparation":record(root/"STATIC_PREPARATION.json"),
      "static_file_manifest":record(root/"STATIC_FILE_MANIFEST.json"),"archive":record(archive),
      "payload_files":len(inventory)+1,"python_ast_count":len(state["compiled_without_execution"]),
      "qualification_calls":0,"bank_reads":0,"model_calls":0}
    jwrite(root/"STATIC_HANDOFF.json",handoff)
    print(json.dumps(handoff,ensure_ascii=False,sort_keys=True))
sys.exit(0 if state["passed"] else 1)
