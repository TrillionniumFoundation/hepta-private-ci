import ast,hashlib,json,os,pathlib,resource,shutil,subprocess,sys,time,traceback,zipfile
ROOT=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-full-initial-law-29c21622-20261226-v1")
EXPECTED="b8cc31b61e7ded050e419a3ad381e067668cf7967dc485ff0c92fe4ecff9b444"
PYTHON="/home/qian-qi/HeptaRuntimeTasks/ndu-minimal-codec-environment-29c21622-20261226-v2/first_build_v2/venv/bin/python3.12"
def sha(b):return hashlib.sha256(b).hexdigest()
def write(path,b):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb",buffering=0) as h:
        view=memoryview(b)
        while view:
            n=h.write(view)
            if not n:raise OSError("write made no progress")
            view=view[n:]
        os.fsync(h.fileno())
    if path.read_bytes()!=b:raise ValueError("readback "+str(path))
def js(path,value):
    write(path,(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
def limits():
    resource.setrlimit(resource.RLIMIT_CPU,(120,130))
    resource.setrlimit(resource.RLIMIT_AS,(2147483648,2147483648))
    resource.setrlimit(resource.RLIMIT_FSIZE,(100663296,100663296))
raw=sys.stdin.buffer.read(1048577)
if len(raw)>1048576 or sha(raw)!=EXPECTED:raise ValueError("source packet identity")
packet=json.loads(raw)
if packet["root"]!=str(ROOT):raise ValueError("owned root")
if shutil.disk_usage(ROOT.parent).free<536870912:raise ValueError("bounded output reserve")
ROOT.mkdir(exist_ok=False)
begin=time.monotonic();records={};failure=None
try:
    write(ROOT/"SOURCE_PACKET.original.json",raw)
    cmdline=pathlib.Path("/proc/self/cmdline").read_bytes()
    write(ROOT/"PROCESS_CMDLINE.original.bin",cmdline)
    argv=cmdline.rstrip(b"\0").split(b"\0")
    write(ROOT/"RUNNER.actual.py",argv[argv.index(b"-c")+1])
    source=ROOT/"source";source.mkdir()
    for name,text in packet["files"].items():
        rel=pathlib.PurePosixPath(name)
        if rel.is_absolute() or ".." in rel.parts or not rel.parts:raise ValueError("source path")
        write(source/name,text.encode())
    mfraw=(source/"SOURCE_MANIFEST.json").read_bytes()
    if sha(mfraw)!=packet["source_manifest_sha256"]:raise ValueError("source manifest")
    mf=json.loads(mfraw);syntax=[]
    for row in mf["files"]:
        path=source/row["path"];b=path.read_bytes()
        if sha(b)!=row["sha256"] or len(b)!=row["bytes"]:raise ValueError("source identity")
        if path.suffix==".py":
            compile(ast.parse(b.decode(),filename=row["path"]),row["path"],"exec",dont_inherit=True)
            syntax.append(row["path"])
    js(ROOT/"SOURCE_ADMISSION.json",{"files":len(packet["files"]),"python_AST_compile_only":syntax,
      "source_manifest_sha256":sha(mfraw),"packet_sha256":EXPECTED,"no_candidate_import_during_admission":True})
    child_code="import sys;sys.path[:0]=["+repr(str(source/"research"))+","+repr(str(source/"legacy"))+"];import qualify_initial_field;qualify_initial_field.run("+repr(sha(mfraw))+","+repr(str(ROOT/"first_numeric_v1"))+")"
    command=[PYTHON,"-I","-B","-c",child_code]
    js(ROOT/"NUMERIC_REQUEST.json",{"argv":command,"cwd":str(source),"timeout_seconds":180,
       "RLIMIT_CPU":[120,130],"RLIMIT_AS":2147483648,"RLIMIT_FSIZE":100663296})
    with (ROOT/"numeric.stdout").open("xb") as out,(ROOT/"numeric.stderr").open("xb") as err:
        child_start=time.monotonic()
        p=subprocess.Popen(command,cwd=source,stdout=out,stderr=err,preexec_fn=limits)
        try:
            code=p.wait(timeout=180);timed_out=False
        except subprocess.TimeoutExpired:
            p.kill();code=p.wait();timed_out=True
        out.flush();err.flush();os.fsync(out.fileno());os.fsync(err.fileno())
    records["numeric"]={"returncode":code,"timed_out":timed_out,"wall_seconds":time.monotonic()-child_start,
        "stdout":{"bytes":(ROOT/"numeric.stdout").stat().st_size,"sha256":sha((ROOT/"numeric.stdout").read_bytes())},
        "stderr":{"bytes":(ROOT/"numeric.stderr").stat().st_size,"sha256":sha((ROOT/"numeric.stderr").read_bytes())}}
    js(ROOT/"NUMERIC_PROCESS.json",records["numeric"])
    if timed_out or code!=0:raise ValueError("bounded numerical child failed")
    result=json.loads((ROOT/"first_numeric_v1/RESULT.json").read_bytes())
    if result["status"]!="PASSED" or result["source_manifest_sha256"]!=sha(mfraw):
        raise ValueError("numerical result source/status")
    words=ROOT/"first_numeric_v1"/result["words"]["file"]
    if words.stat().st_size!=result["words"]["bytes"] or sha(words.read_bytes())!=result["words"]["sha256"]:
        raise ValueError("numerical words whole SHA")
    records["result"]=result
except BaseException as e:
    failure={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
finally:
    after=[]
    for name,text in packet["files"].items():
        path=ROOT/"source"/name
        actual=path.read_bytes() if path.is_file() else None
        after.append({"path":name,"same":actual==text.encode()})
    js(ROOT/"SOURCE_AFTER.json",{"all_same":all(x["same"] for x in after),"files":after})
    if not all(x["same"] for x in after) and failure is None:
        failure={"type":"SourceChanged","message":"source after differs"}
    process={"schema":"hepta.initial-law.actual-process.v1","status":"PASSED" if failure is None else "FAILED",
       "source_manifest_sha256":packet["source_manifest_sha256"],"normal_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
       "normal_job_identity_from_environment_only":True,"wall_seconds":time.monotonic()-begin,
       "records":records,"failure":failure}
    js(ROOT/"PROCESS.json",process)
    members=[]
    for path in sorted(ROOT.rglob("*")):
        if path.is_file():
            b=path.read_bytes();members.append({"path":path.relative_to(ROOT).as_posix(),"bytes":len(b),"sha256":sha(b)})
    if sum(x["bytes"] for x in members)>134217728:raise ValueError("output member budget")
    js(ROOT/"ARTIFACT_MANIFEST.json",{"files":members,"self_excluded":True})
    archive=ROOT/"INITIAL_LAW_OPERATOR_QUALIFICATION.original.zip"
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_STORED) as z:
        for path in sorted(ROOT.rglob("*")):
            if path.is_file() and path!=archive:z.write(path,path.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:raise ValueError("archive CRC")
        for row in members:
            b=z.read(row["path"])
            if len(b)!=row["bytes"] or sha(b)!=row["sha256"]:raise ValueError("archive member SHA")
        count=len(z.namelist())
    ab=archive.read_bytes()
    handoff={"status":process["status"],"source_manifest_sha256":packet["source_manifest_sha256"],
      "archive":{"path":str(archive),"bytes":len(ab),"sha256":sha(ab),"members":count},
      "process":str(ROOT/"PROCESS.json"),"wall_seconds":process["wall_seconds"],
      "numeric_process":records.get("numeric"),"failure":failure}
    js(ROOT/"HANDOFF.json",handoff)
    print(json.dumps(handoff,sort_keys=True),flush=True)
if failure is not None:raise SystemExit(1)
