import hashlib,json,os,pathlib,subprocess,sys,time,traceback
p=json.loads(sys.stdin.readline())
root=pathlib.Path("/var/tmp/hepta-gov02-v2-82bfb0d6061d-2369f178")
repo=root/"repo"
(root/"resume_setup_02.py").write_text(p["runner"],encoding="utf-8")
env=os.environ.copy()
for k in ("GIT_DIR","GIT_WORK_TREE","GIT_INDEX_FILE","GIT_OBJECT_DIRECTORY","GIT_ALTERNATE_OBJECT_DIRECTORIES"):env.pop(k,None)
env.update(GIT_TERMINAL_PROMPT="0",GIT_NO_LAZY_FETCH="1",PYTHONDONTWRITEBYTECODE="1")
rec={"schema":"hepta.gov02-resume-setup.v1","base_commit":p["main"],"phases":[],"success":False}
def run(label,args,timeout=120,required=True):
    t=time.monotonic()
    try:
        q=subprocess.run(args,cwd=repo,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout)
        out,err,rc=q.stdout,q.stderr,q.returncode
    except subprocess.TimeoutExpired as e:out,err,rc=e.stdout or b"",e.stderr or b"",124
    (root/(label+".stdout")).write_bytes(out);(root/(label+".stderr")).write_bytes(err)
    row={"phase":label,"exit_code":rc,"seconds":time.monotonic()-t,"stdout_bytes":len(out),"stderr_bytes":len(err),"stdout_sha256":hashlib.sha256(out).hexdigest(),"stderr_sha256":hashlib.sha256(err).hexdigest()}
    rec["phases"].append(row);print(json.dumps(row),flush=True)
    if required and rc:raise RuntimeError(label+" failed")
    return rc,out
try:
    assert repo.is_dir()
    rc,_=run("resume02_object",["git","cat-file","-e",p["main"]+"^{commit}"],required=False)
    if rc:
        run("resume02_fetch_github",["git","-c","core.deltaBaseCacheLimit=16m","-c","core.packedGitLimit=64m","fetch","--no-tags","--no-write-fetch-head","--depth=1","https://github.com/TrillionniumFoundation/hepta-private-ci.git",p["main"]],timeout=150)
    _,out=run("resume02_tree_sizes",["git","ls-tree","-rl",p["main"]])
    total=0
    for line in out.decode().splitlines():
        a=line.split("\t",1)[0].split()
        if len(a)>3 and a[3].isdigit():total+=int(a[3])
    rec["tracked_bytes"]=total
    s=os.statvfs(root);rec["available_bytes_before_checkout"]=s.f_bavail*s.f_frsize
    if total>rec["available_bytes_before_checkout"]//2:raise RuntimeError("insufficient conservative checkout space")
    run("resume02_checkout",["git","checkout","--detach",p["main"]],timeout=150)
    _,head=run("resume02_head",["git","rev-parse","HEAD"])
    assert head.decode().strip()==p["main"]
    checker=repo/"scripts/hepta-docs.py"
    assert hashlib.sha256(checker.read_bytes()).hexdigest()=="63adeefe7231e970b21b8d6a3014986fcb8cf16f1741f4a36b9dd4717196e33d"
    rec["base_checker_sha256"]=hashlib.sha256(checker.read_bytes()).hexdigest()
    for row in p["sources"]:
        f=repo/row["path"]
        if row["path"]!="scripts/hepta-docs.py":assert not f.exists()
        data=row["text"].encode()
        assert hashlib.sha256(data).hexdigest()==row["sha256"]
        f.write_bytes(data)
    run("resume02_intent",["git","add","--intent-to-add","scripts/hepta_legacy_documents.py","scripts/test_hepta_legacy_documents.py"])
    _,out=run("resume02_numstat",["git","diff","--numstat"])
    rec["numstat"]=out.decode()
    rec["candidate_sources"]=[{"path":r["path"],"sha256":hashlib.sha256((repo/r["path"]).read_bytes()).hexdigest()} for r in p["sources"]]
    rec["success"]=True
except Exception as e:
    rec["failure_type"]=type(e).__name__;rec["failure"]=str(e)
finally:
    (root/"RESUME_SETUP_02.json").write_text(json.dumps(rec,indent=2)+"\n")
    print(json.dumps({"success":rec["success"],"failure":rec.get("failure"),"base_commit":rec["base_commit"]}),flush=True)
sys.exit(0 if rec["success"] else 1)
