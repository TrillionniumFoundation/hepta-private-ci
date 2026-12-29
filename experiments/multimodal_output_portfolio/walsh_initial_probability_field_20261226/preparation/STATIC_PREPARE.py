import ast,hashlib,json,os,pathlib,resource,sys,time,traceback,zipfile
resource.setrlimit(resource.RLIMIT_CPU,(25,30))
resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(8<<20,8<<20))
packet_path=pathlib.Path(sys.argv[1]);expected=sys.argv[2]
raw=packet_path.read_bytes()
if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError("Immutable source packet SHA")
packet=json.loads(raw);root=pathlib.Path(packet["root"])
root.mkdir(parents=False,exist_ok=False)
prep=root/"preparation";prep.mkdir()
def write(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        at=0
        while at<len(raw):
            n=os.write(fd,memoryview(raw)[at:])
            if not 0<n<=len(raw)-at:raise OSError("Metadata write progress")
            at+=n
        os.fsync(fd)
    finally:os.close(fd)
    if path.read_bytes()!=raw:raise ValueError("Actual metadata readback")
def save(path,value):
    write(path,(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
started=time.monotonic()
write(root/"SOURCE_PACKET.original.json",raw)
write(prep/"STATIC_SCRIPT.original.py",pathlib.Path(__file__).read_bytes())
try:
    rows={};ast_rows=[]
    for key,directory,manifest_name,pin in (
      ("science_files","source","SOURCE_MANIFEST.json","source_manifest_sha256"),
      ("executor_files","execution","EXECUTOR_MANIFEST.json","executor_manifest_sha256")):
        target=root/directory;target.mkdir()
        files=packet[key]
        mraw=files[manifest_name].encode()
        if identity(mraw)["sha256"]!=packet[pin]:raise ValueError("Manifest identity")
        manifest=json.loads(mraw)
        if set(files)!=set(manifest["files"])|{manifest_name}:raise ValueError("Closed source map")
        for name,text in sorted(files.items()):
            relative=pathlib.Path(name)
            if relative.is_absolute() or ".." in relative.parts or relative.as_posix()!=name:
                raise ValueError("Source path")
            data=text.encode();got=identity(data)
            if name!=manifest_name and got!=manifest["files"][name]:
                raise ValueError("Frozen member identity "+name)
            path=target/name;write(path,data)
            rows[directory+"/"+name]=got
            if name.endswith(".py"):
                parsed=ast.parse(data,filename=str(path))
                compile(parsed,str(path),"exec",dont_inherit=True)
                ast_rows.append({"path":directory+"/"+name,**got,
                     "AST":True,"compile_only":True,"imported":False})
    save(prep/"PENDING_SCIENCE_REQUEST.json",packet["pending_science_request"])
    report={"schema":"hepta.walsh.static-preparation.v1","status":"PASSED",
      "root":str(root),"packet":identity(raw),"source_manifest_sha256":packet["source_manifest_sha256"],
      "executor_manifest_sha256":packet["executor_manifest_sha256"],"members":rows,
      "member_count":len(rows),"python_count":len(ast_rows),"AST_compile_only":ast_rows,
      "runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),"python":sys.version,
      "argv":sys.argv,"actual_limits":{k:list(resource.getrlimit(v)) for k,v in
           (("CPU",resource.RLIMIT_CPU),("AS",resource.RLIMIT_AS),("FSIZE",resource.RLIMIT_FSIZE))},
      "wall_seconds":time.monotonic()-started,"candidate_imports":0,"model_calls":0,
      "rank_calls":0,"numerical_qualification_calls":0,"new_target_or_bank_reads":0}
    save(prep/"STATIC_REPORT.json",report)
    handoff={"schema":"hepta.walsh.static-handoff.v1","status":"SOURCE_ONLY_STATIC_PASSED",
       "root":str(root),"source_packet":str(root/"SOURCE_PACKET.original.json"),
       "packet":identity(raw),"source_manifest_sha256":packet["source_manifest_sha256"],
       "executor_manifest_sha256":packet["executor_manifest_sha256"],
       "report":identity((prep/"STATIC_REPORT.json").read_bytes()),"source_files":len(rows),
       "AST_compile_only":len(ast_rows),"scientific_execution":0,
       "pending_science_request":str(prep/"PENDING_SCIENCE_REQUEST.json"),
       "runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID")}
    save(prep/"STATIC_HANDOFF.json",handoff)
    files={}
    for p in sorted(root.rglob("*")):
        if p.is_file():files[p.relative_to(root).as_posix()]=identity(p.read_bytes())
    save(prep/"STATIC_FILE_MANIFEST.json",{"files":files})
    archive=pathlib.Path(str(root)+".static.original.zip")
    members={}
    with archive.open("xb") as file:
        with zipfile.ZipFile(file,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for p in sorted(root.rglob("*")):
                if p.is_file():
                    name=p.relative_to(root).as_posix();members[name]=identity(p.read_bytes());z.write(p,name)
        file.flush();os.fsync(file.fileno())
    with zipfile.ZipFile(archive) as z:
        if z.namelist()!=list(members):raise ValueError("Static ZIP member order")
        for name,wanted in members.items():
            if identity(z.read(name))!=wanted:raise ValueError("Static ZIP full SHA/CRC")
    save(prep/"STATIC_ARCHIVE_RECEIPT.json",{"archive":{"path":str(archive),**identity(archive.read_bytes())},
       "members":members,"all_members_SHA_CRC":True,"science_execution":0})
    print(json.dumps({"status":"PASSED","root":str(root),"files":len(rows),
       "AST_compile_only":len(ast_rows),"science_execution":0,
       "source_manifest_sha256":packet["source_manifest_sha256"],
       "executor_manifest_sha256":packet["executor_manifest_sha256"]},sort_keys=True),flush=True)
except BaseException as error:
    save(prep/"STATIC_FAILURE.json",{"type":type(error).__name__,"message":str(error),
       "traceback":traceback.format_exc(),"scientific_execution":0})
    raise
