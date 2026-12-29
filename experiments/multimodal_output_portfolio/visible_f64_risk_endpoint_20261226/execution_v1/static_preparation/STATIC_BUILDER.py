import ast,hashlib,json,os,pathlib,sys,time,traceback,zipfile
START=time.monotonic()
EXPECTED_PACKET="e99c0f7fad8e7af77def04ea1e9bb176a730042ddf67fa57e3532a0875414434"
raw=sys.stdin.buffer.read(1048577)
if len(raw)>1048576 or hashlib.sha256(raw).hexdigest()!=EXPECTED_PACKET:
    raise ValueError("Complete frozen packet identity")
packet=json.loads(raw)
root=pathlib.Path(packet["owned_work_root"])
if root!=pathlib.Path("/home/qian-qi/work/ndu-visible-f64-risk-endpoint-29c21622-20261226-v1"):
    raise ValueError("Fixed new owned source directory")
root.mkdir()
def identity(data):
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
def encoded(value):
    return (json.dumps(value,ensure_ascii=True,sort_keys=True,indent=2)+"\n").encode("ascii")
def put(name,data):
    path=root/name;path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb",buffering=0) as stream:
        view=memoryview(data)
        while view:
            count=stream.write(view)
            if type(count) is not int or count<=0 or count>len(view):
                raise OSError("Full static write progress")
            view=view[count:]
        os.fsync(stream.fileno())
    if path.read_bytes()!=data:
        raise OSError("Static write readback")
    return identity(data)
try:
    put("SOURCE_PACKET.original.json",raw)
    all_files={}
    for directory,key in (("source_v1","science_files"),("execution_v1","executor_files")):
        for name,text in packet[key].items():
            rel=pathlib.Path(name)
            if rel.is_absolute() or ".." in rel.parts:
                raise ValueError("Relative frozen source member")
            path=directory+"/"+name
            all_files[path]=put(path,text.encode("utf8"))
        manifest_name="SOURCE_MANIFEST.json" if directory=="source_v1" else "EXECUTOR_MANIFEST.json"
        expected=packet["science_manifest" if directory=="source_v1" else "executor_manifest"]
        stored=(root/directory/manifest_name).read_bytes()
        if hashlib.sha256(stored).hexdigest()!=expected:
            raise ValueError("Manifest identity")
        declared=json.loads(stored)["files"]
        if set(declared)!=(set(packet[key])-{manifest_name}):
            raise ValueError("Exact source set")
        for name,row in declared.items():
            if all_files[directory+"/"+name]!={"bytes":row["bytes"],"sha256":row["sha256"]}:
                raise ValueError("Manifest member differs")
    if len(all_files)!=22:
        raise ValueError("Fixed source/executor file count")
    ast_rows=[]
    for name in sorted(all_files):
        if name.endswith(".py"):
            data=(root/name).read_bytes()
            syntax=ast.parse(data.decode("utf8"),filename=str(root/name))
            compile(syntax,str(root/name),"exec")
            ast_rows.append({"file":name,**identity(data),"ast":True,"compile_only":True,"candidate_imported":False})
    if len(ast_rows)!=10:
        raise ValueError("Fixed ten Python files")
    exe=pathlib.Path(sys.executable).resolve(strict=True)
    receipt={"schema":"risk.visible-f64-endpoint.actual-static-preparation.v1",
        "passed":True,"files":all_files,"ast_results":ast_rows,
        "source_manifest":packet["science_manifest"],"executor_manifest":packet["executor_manifest"],
        "packet":identity(raw),"runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
        "executable":str(exe),"executable_identity":identity(exe.read_bytes()),
        "python_version":sys.version,"candidate_imports":0,"qualification_calls":0,
        "model_calls":0,"bank_reads":0,"exp_calls":0,"smt_calls":0,"native_calls":0,
        "wall_seconds":time.monotonic()-START,"scientific_sources_changed":False}
    put("STATIC_PREPARATION.json",encoded(receipt))
    put("SOURCE_ONLY_NOTICE.json",encoded({"source_packet_blob":"837de907a523130bb79b8d36ebee0cc8dbc2e186",
        "scientific_source_original_commit":packet["original_science_commit"],
        "science":0,"candidate_imports":0,"scope":"create-only bytes and AST/compile metadata only",
        "source_manifest":packet["science_manifest"],"executor_manifest":packet["executor_manifest"]}))
    archive_members={}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            archive_members[path.relative_to(root).as_posix()]=identity(path.read_bytes())
    put("SOURCE_ARCHIVE_MANIFEST.json",encoded({"files":archive_members}))
    archive_members["SOURCE_ARCHIVE_MANIFEST.json"]=identity((root/"SOURCE_ARCHIVE_MANIFEST.json").read_bytes())
    archive=root/"SOURCE_ONLY.original.zip"
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as output:
        for name in archive_members:
            output.writestr(name,(root/name).read_bytes())
    with archive.open("rb") as stream:
        os.fsync(stream.fileno())
    with zipfile.ZipFile(archive,"r") as saved:
        if set(saved.namelist())!=set(archive_members) or saved.testzip() is not None:
            raise ValueError("Static archive membership/CRC")
        for name,record in archive_members.items():
            if identity(saved.read(name))!=record:
                raise ValueError("Static archive member bytes")
    publication={}
    for name in all_files:
        publication[packet["git_prefix"]+"/"+name]=(root/name).read_text()
    for name in ("STATIC_PREPARATION.json","SOURCE_ONLY_NOTICE.json","SOURCE_ARCHIVE_MANIFEST.json"):
        publication[packet["git_prefix"]+"/execution_v1/static_preparation/"+name]=(root/name).read_text()
    groups=[];current={}
    def finish():
        if current:
            name="PUBLICATION_GROUP_"+str(len(groups)+1).zfill(2)+".json"
            body=encoded({"files":current})
            record=put(name,body)
            groups.append({"path":str(root/name),"members":len(current),**record})
            current.clear()
    for name,text in publication.items():
        trial={**current,name:text}
        if len(encoded({"files":trial}))>80000 and current:
            finish()
        current[name]=text
    finish()
    handoff={"schema":"risk.visible-f64-endpoint.static-handoff.v1","passed":True,
        "source_manifest":packet["science_manifest"],"executor_manifest":packet["executor_manifest"],
        "source_files":22,"python_ast_only":10,"science_calls":0,
        "static_receipt":{"path":str(root/"STATIC_PREPARATION.json"),**identity((root/"STATIC_PREPARATION.json").read_bytes())},
        "source_archive":{"path":str(archive),**identity(archive.read_bytes()),"members":len(archive_members)},
        "publication_groups":groups,"publication_members":len(publication),
        "normal_h_terminal_required":True,"archive_precedes_handoff":True}
    put("FINAL_HANDOFF.json",encoded(handoff))
    print(json.dumps(handoff,sort_keys=True),flush=True)
except BaseException as error:
    failure={"passed":False,"type":type(error).__name__,"message":str(error),
        "traceback":traceback.format_exc(),"science":0,"candidate_imports":0}
    try:
        put("STATIC_FAILURE.json",encoded(failure))
    except BaseException as secondary:
        failure["preservation_error"]=str(secondary)
    print(json.dumps(failure,sort_keys=True),flush=True)
    raise
