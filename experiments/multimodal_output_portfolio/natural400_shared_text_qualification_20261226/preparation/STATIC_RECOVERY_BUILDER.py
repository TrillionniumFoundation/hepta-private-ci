import ast,hashlib,json,os,platform,resource,sys,time,traceback,zipfile
from pathlib import Path
t0=time.monotonic()
ROOT=Path("/home/qian-qi/work/ndu-shared-text-qualification-29c21622-20261226-v1")
KEY="ndu-shared-text-source-static-recovery-29c21622-20261226-v1"
def rec(b): return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def enc(v): return (json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
def create(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);n=0
    try:
        while n<len(b):
            k=os.write(fd,b[n:])
            if type(k) is not int or not 0<k<=len(b)-n: raise OSError("write-all progress")
            n+=k
        os.fsync(fd)
    finally: os.close(fd)
    if p.read_bytes()!=b: raise OSError("full byte readback")
    return rec(b)
def put(n,v): return create(ROOT/"preparation"/n,enc(v))
raw=sys.stdin.buffer.read(1048577)
if hashlib.sha256(raw).hexdigest()!="1e7a2ad93cb5ba56ef58db329d2913a3840d6ede4b27816ef6e6b0fbf4157741": raise ValueError("packet SHA")
p=json.loads(raw)
if p["rog_root"]!=str(ROOT) or p["numerical_execution"] is not False or p["candidate_imports"]!=0: raise ValueError("source-only")
groups=(("source_files","source","SOURCE_MANIFEST.json",p["source_manifest"]),("executor_files","execution","EXECUTOR_MANIFEST.json",p["executor_manifest"]))
if len(p["source_files"])!=13 or len(p["executor_files"])!=9: raise ValueError("22 files")
for field,d,m,h in groups:
    files=p[field];mf=json.loads(files[m])
    if hashlib.sha256(files[m].encode()).hexdigest()!=h or set(mf["files"])|{m}!=set(files): raise ValueError("manifest")
    for n,s in files.items():
        if not isinstance(s,str) or "/" in n or "\\" in n or n in ("",".",".."): raise ValueError("filename")
        if n!=m and rec(s.encode())!=mf["files"][n]: raise ValueError("source bytes "+n)
ROOT.mkdir(parents=False,exist_ok=False)
(ROOT/"preparation").mkdir()
status=1;written={}
try:
    limits={"RLIMIT_CPU":(30,35),"RLIMIT_AS":(536870912,536870912),"RLIMIT_FSIZE":(33554432,33554432),"RLIMIT_CORE":(0,0)}
    for n,v in limits.items(): resource.setrlimit(getattr(resource,n),v)
    put("STATIC_RECOVERY_INTENT.json",{"schema":"shared-text.source-only-static-recovery.intent.v1","idempotency_key":KEY,
        "prior_key":"ndu-shared-text-source-static-29c21622-20261226-v1","prior_status":"UNKNOWN",
        "prior_not_replayed":True,"root_authorized_new_create_only_static_job":True,
        "prior_observations":{"functions_store":"lost","inventory":"source time budget exceeded; no partial inventory","target_root":"not found by normal file_info and view"},
        "packet_blob":"394711ddd2080c4b1acd77540bdf6d64c6ac5638","packet":rec(raw),
        "candidate_imports":0,"qualification_calls":0,"models":0,"bank_reads":0,"eval_reads":0})
    create(ROOT/"preparation"/"SOURCE_PACKET.json",raw)
    for field,d,m,h in groups:
        for n,s in p[field].items(): written[d+"/"+n]=create(ROOT/d/n,s.encode())
    parsed=[]
    for field,d,m,h in groups:
        for n,s in p[field].items():
            if n.endswith(".py"):
                tree=ast.parse(s,filename=d+"/"+n);compile(tree,d+"/"+n,"exec",dont_inherit=True);parsed.append(d+"/"+n)
            elif n.endswith(".json"): json.loads(s)
        actual={str(f.relative_to(ROOT/d)) for f in (ROOT/d).rglob("*") if f.is_file()}
        if actual!=set(p[field]): raise ValueError("exact closure")
        for n,s in p[field].items():
            if (ROOT/d/n).read_bytes()!=s.encode(): raise ValueError("final source equality")
    if len(parsed)!=10: raise ValueError("ten AST/compile-only")
    exe=Path(sys.executable).resolve(strict=True)
    report={"schema":"shared-text.static-recovery.result.v1","passed":True,"new_logical_key":KEY,
        "prior_original_status":"UNKNOWN","original_candidate_changed":False,
        "source_manifest":p["source_manifest"],"executor_manifest":p["executor_manifest"],"packet":rec(raw),
        "files":written,"file_count":len(written),"ast_compile_count":len(parsed),"ast_compile_paths":parsed,
        "candidate_imports":0,"solver_calls":0,"qualifications":0,"models":0,"bank_reads":0,"eval_reads":0,
        "actual_environment":{"executable":str(exe),"executable_record":rec(exe.read_bytes()),
            "python_version":sys.version,"implementation":platform.python_implementation(),"platform":platform.platform(),
            "byteorder":sys.byteorder,"nice":os.getpriority(os.PRIO_PROCESS,0),
            "limits":{n:list(resource.getrlimit(getattr(resource,n))) for n in limits},
            "runtime_job_environment":{k:v for k,v in os.environ.items() if k in ("HEPTA_PROCESS_JOB_ID","HEPTA_RUNTIME_JOB_ID","H_PROCESS_JOB_ID")}},
        "elapsed_seconds":time.monotonic()-t0}
    put("STATIC_PREPARATION.json",report)
    zp=ROOT/"preparation"/"SOURCE_STATIC_ORIGINALS.zip"
    names=sorted(written)+["preparation/"+n for n in ("STATIC_RECOVERY_INTENT.json","SOURCE_PACKET.json","STATIC_PREPARATION.json")]
    with zipfile.ZipFile(zp,"x",compression=zipfile.ZIP_STORED) as z:
        for n in names:z.writestr(n,(ROOT/n).read_bytes())
    with open(zp,"rb") as f:os.fsync(f.fileno())
    with zipfile.ZipFile(zp) as z:
        if z.testzip() is not None or z.namelist()!=names:raise ValueError("ZIP membership/CRC")
        for n in names:
            if z.read(n)!=(ROOT/n).read_bytes():raise ValueError("ZIP bytes")
    result={"schema":"shared-text.static-recovery.archive.v1","passed":True,"root":str(ROOT),
        "new_logical_key":KEY,"prior_original_status":"UNKNOWN","source_manifest":p["source_manifest"],
        "executor_manifest":p["executor_manifest"],"static_report":rec((ROOT/"preparation"/"STATIC_PREPARATION.json").read_bytes()),
        "source_files":13,"executor_files":9,"python_ast_compile":10,
        "archive_path":str(zp),"archive":rec(zp.read_bytes()),"archive_members":len(names),
        "all_archive_members_crc_sha_and_bytes_verified":True,"candidate_imports":0,"qualifications":0,
        "models":0,"bank_reads":0,"eval_reads":0}
    put("STATIC_RESULT.json",result)
    status=0
    print(json.dumps(result,sort_keys=True),flush=True)
except BaseException as e:
    status=1
    failure={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc(),"written":written,
             "candidate_imports":0,"qualifications":0,"prior_original_status":"UNKNOWN"}
    try:put("STATIC_FAILURE.json",failure)
    except BaseException as pe:print("PRESERVATION_ERROR "+repr(pe),file=sys.stderr,flush=True)
    print(json.dumps(failure,sort_keys=True),file=sys.stderr,flush=True)
raise SystemExit(status)
