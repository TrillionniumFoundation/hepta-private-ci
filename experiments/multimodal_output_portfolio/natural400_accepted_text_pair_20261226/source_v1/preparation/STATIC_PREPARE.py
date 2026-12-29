import ast, hashlib, json, os, pathlib, sys, time, traceback, zipfile
START=time.monotonic()
BASE=pathlib.Path("/home/qian-qi/work/ndu-natural400-accepted-text-pair-29c21622-20261226-v1")
PREFIX="experiments/multimodal_output_portfolio/natural400_accepted_text_pair_20261226/source_v1"
BASE.mkdir(parents=False,exist_ok=False)
def rec(raw): return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def put(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    failed=None
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view)
            if type(n) is not int or not 0<n<=len(view): raise OSError("Incomplete static write")
            view=view[n:]
        os.fsync(fd)
    except BaseException as e: failed=e
    finally:
        try:os.close(fd)
        except BaseException as e:
            if failed is None:failed=e
    if failed is not None:raise failed
    if path.read_bytes()!=raw:raise OSError("Static readback differs")
def js(path,obj):put(path,(json.dumps(obj,sort_keys=True,indent=2,ensure_ascii=False)+"\n").encode())
out={}
try:
    raw=sys.stdin.buffer.read(1048577)
    if len(raw)>1048576:raise ValueError("Bounded complete source packet")
    put(BASE/"SOURCE_PACKET.original.json",raw)
    p=json.loads(raw)
    if p["owned_work_root"]!=str(BASE) or p["source_prefix"]!=PREFIX:raise ValueError("Fixed source work")
    groups=(("science_files","SOURCE_MANIFEST.json","science_manifest",BASE/"frozen_source"),
            ("executor_files","EXECUTOR_MANIFEST.json","executor_manifest",BASE/"frozen_source/execution"))
    files={};checks=[]
    for key,mf,identity,root in groups:
        root.mkdir(parents=True,exist_ok=False)
        for name,text in p[key].items():
            if "/" in name or "\\" in name or pathlib.Path(name).name!=name:raise ValueError("Flat declared source")
            b=text.encode("utf-8");put(root/name,b)
            files[str((root/name).relative_to(BASE))]=rec(b)
        m=json.loads((root/mf).read_bytes())
        if rec((root/mf).read_bytes())["sha256"]!=p[identity]:raise ValueError("Original aggregate SHA")
        if set(m["files"])!=set(p[key])-{mf}:raise ValueError("Complete declared source membership")
        for name,wanted in m["files"].items():
            b=(root/name).read_bytes()
            if rec(b)!=wanted:raise ValueError("Declared static member identity")
            if name.endswith(".py"):
                tree=ast.parse(b.decode("utf-8"),filename=str(root/name))
                compile(tree,str(root/name),"exec",dont_inherit=True,optimize=0)
                checks.append({"file":str((root/name).relative_to(BASE)),"ast":True,
                               "compile_only":True,"candidate_imported":False,**rec(b)})
    receipt={"schema":"accepted-text-pair.static-preparation.v1","passed":True,
      "source_manifest":p["science_manifest"],"executor_manifest":p["executor_manifest"],
      "packet":rec(raw),"files":files,"python_files_checked":len(checks),"ast_results":checks,
      "executable":sys.executable,"executable_identity":rec(pathlib.Path(sys.executable).read_bytes()),
      "python_version":sys.version,"runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
      "candidate_imports":0,"model_calls":0,"bank_reads":0,"codec_calls":0,
      "qualification_calls":0,"source_bytes_changed":False,"wall_seconds":time.monotonic()-START}
    js(BASE/"STATIC_PREPARATION.json",receipt)
    publication=[]
    for n,text in p["science_files"].items():publication.append({"path":PREFIX+"/"+n,"content":text,**rec(text.encode())})
    for n,text in p["executor_files"].items():publication.append({"path":PREFIX+"/execution/"+n,"content":text,**rec(text.encode())})
    publication.append({"path":PREFIX+"/preparation/STATIC_PREPARATION.json",
                        "content":(BASE/"STATIC_PREPARATION.json").read_text(),**rec((BASE/"STATIC_PREPARATION.json").read_bytes())})
    chunks=[];current=[]
    for row in publication:
        trial={"schema":"hepta.publication-text-group.v1","files":current+[row]}
        b=(json.dumps(trial,ensure_ascii=False,indent=2)+"\n").encode()
        if len(b)>90000 and current:
            chunks.append(current);current=[row]
        else:current.append(row)
    if current:chunks.append(current)
    group_index=[]
    for i,rows in enumerate(chunks,1):
        path=BASE/("PUBLICATION_GROUP_%02d.json"%i)
        js(path,{"schema":"hepta.publication-text-group.v1","files":rows})
        group_index.append({"path":str(path),"members":len(rows),**rec(path.read_bytes())})
    archive=BASE/"SOURCE_ONLY_FULL.original.zip"
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_STORED) as z:
        for path in sorted(BASE.rglob("*")):
            if path.is_file() and path!=archive:z.write(path,str(path.relative_to(BASE)))
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            if z.read(info.filename)!=(BASE/info.filename).read_bytes():raise ValueError("Complete static ZIP mismatch")
    handoff={"schema":"accepted-text-pair.static-handoff.v1","passed":True,
      "science_manifest":p["science_manifest"],"executor_manifest":p["executor_manifest"],
      "static_receipt":{"path":str(BASE/"STATIC_PREPARATION.json"),**rec((BASE/"STATIC_PREPARATION.json").read_bytes())},
      "source_archive":{"path":str(archive),**rec(archive.read_bytes())},
      "publication_groups":group_index,"publication_members":len(publication),
      "new_scientific_calls":0,"actual_status_still_requires_normal_h":True,
      "archive_is_before_handoff_creation":True}
    js(BASE/"FINAL_HANDOFF.json",handoff);out=handoff
except BaseException as e:
    out={"passed":False,"error_type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc(),
      "new_scientific_calls":0,"wall_seconds":time.monotonic()-START}
    try:js(BASE/"STATIC_FAILURE.json",out)
    except BaseException as second:out["retention_error"]=repr(second)
    print(json.dumps(out,sort_keys=True),flush=True)
    raise
print(json.dumps(out,sort_keys=True),flush=True)
