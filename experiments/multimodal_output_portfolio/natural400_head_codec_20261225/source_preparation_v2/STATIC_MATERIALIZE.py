import ast,hashlib,json,os,pathlib,sys,time,traceback
started=time.monotonic()
root=pathlib.Path("/home/qian-qi/work/ndu-natural400-head-codec-29c21622-20261225-v2")
raw=sys.stdin.buffer.read((1<<20)+1)
if len(raw)>1<<20:raise ValueError("Fixed static packet cap")
root.mkdir(parents=True,exist_ok=False)
os.umask(0o077)
def save(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        p=0
        while p<len(data):
            n=os.write(fd,memoryview(data)[p:])
            if not 0<n<=len(data)-p:raise OSError("Invalid static write progress")
            p+=n
        os.fsync(fd)
    finally:os.close(fd)
    if path.read_bytes()!=data:raise OSError("Static written bytes differ")
def rec(data):return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
save(root/"SOURCE_PACKET.original.json",raw)
rows={};parsed=[];failure=None
try:
    packet=json.loads(raw)
    if packet.get("scientific_execution") is not False:raise ValueError("Source-only packet")
    if any(n=="numpy" or n.startswith("numpy.") for n in sys.modules):raise ValueError("Unexpected NumPy import")
    for group,prefix,mf,pin in (
       ("science_files","source","SOURCE_MANIFEST.json","science_manifest"),
       ("executor_files","source/execution","EXECUTOR_MANIFEST.json","executor_manifest")):
        files=packet[group]
        if rec(files[mf].encode())["sha256"]!=packet[pin]:raise ValueError("Manifest differs")
        expected=json.loads(files[mf])["files"]
        if set(files)!=set(expected)|{mf}:raise ValueError("Complete packet map differs")
        for name,text in files.items():
            if "/" in name or name in (".","..") or not isinstance(text,str):raise ValueError("Flat source path")
            data=text.encode()
            if name!=mf and rec(data)!=expected[name]:raise ValueError("Member SHA differs")
            path=root/prefix/name;save(path,data);rows[prefix+"/"+name]=rec(data)
    for name,row in rows.items():
        path=root/name
        if path.suffix==".py":
            text=path.read_text()
            tree=ast.parse(text,filename=name)
            compile(tree,name,"exec",dont_inherit=True,optimize=0)
            parsed.append(name)
        elif path.suffix==".json":json.loads(path.read_bytes())
    run_text=(root/"source/RUN_FIRST_QUALIFICATION.md").read_text()
    if "science ZIP96MiB、outer ZIP192MiB" not in run_text or "ZIP125MiB" in run_text or "ZIP64MiB" in run_text:
        raise ValueError("Revised documentation archive clause differs")
    protocol=json.loads((root/"source/PROTOCOL.json").read_bytes())
    plan=json.loads((root/"source/execution/PLAN_FIXED.json").read_bytes())
    if len(protocol["case_names"])!=25 or len(set(protocol["case_names"]))!=25:
        raise ValueError("Static fixed case list differs")
    if protocol["case_names"]!=plan["case_names"] or protocol["resources"]!=plan["resources"]:
        raise ValueError("Static plan/protocol disagree")
    if protocol["expected_actual_counts_on_complete_success"]!=plan["expected_actual_counts"]:
        raise ValueError("Static count declarations disagree")
    provenance=json.loads((root/"source/SOURCE_PROVENANCE.json").read_bytes())
    for name,wanted in provenance["original_modules_unchanged"].items():
        if rows["source/"+name]!=wanted:raise ValueError("Original module changed")
    if any(n=="numpy" or n.startswith("numpy.") for n in sys.modules):raise ValueError("Unexpected numerical import")
except BaseException as e:
    failure={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
    save(root/"STATIC_FAILURE.json",(json.dumps(failure,indent=2)+"\n").encode())
result={"schema":"hepta.natural400.head-codec-static-preparation.v2-doc-revision","passed":failure is None,
    "packet":rec(raw),"source_manifest":packet["science_manifest"],
    "executor_manifest":packet["executor_manifest"],"files":rows,
    "python_ast_compile_only":parsed,"scientific_imports":0,"numeric_qualification_calls":0,
    "model_calls":0,"parameter_updates":0,"actual_runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
    "wall_seconds":time.monotonic()-started,"error":failure}
save(root/"STATIC_PREPARATION.json",(json.dumps(result,sort_keys=True,indent=2)+"\n").encode())
print(json.dumps({"passed":result["passed"],"files":len(rows),"compiled_without_execution":len(parsed),
  "source_manifest":packet["science_manifest"],"executor_manifest":packet["executor_manifest"],
  "scientific_calls":0,"wall_seconds":result["wall_seconds"]},sort_keys=True))
sys.exit(0 if failure is None else 1)
