import ast,hashlib,json,os,pathlib,re,subprocess,sys,time
p=json.loads(sys.stdin.readline())
root=pathlib.Path("/var/tmp/hepta-gov02-v2-82bfb0d6061d-2369f178")
repo=root/"repo"
(root/"validate_04.py").write_text(p["runner"],encoding="utf-8")
(root/"VALIDATION_INPUT_04.json").write_text(json.dumps({k:v for k,v in p.items() if k not in ("runner","sources")},indent=2)+"\n")
env=os.environ.copy()
for k in ("GIT_DIR","GIT_WORK_TREE","GIT_INDEX_FILE","GIT_OBJECT_DIRECTORY","GIT_ALTERNATE_OBJECT_DIRECTORIES"):env.pop(k,None)
env.update(GIT_TERMINAL_PROMPT="0",GIT_NO_LAZY_FETCH="1",PYTHONDONTWRITEBYTECODE="1",PYTHONUNBUFFERED="1")
tmp=root/"tmp";tmp.mkdir(exist_ok=True);env["TMPDIR"]=str(tmp)
rec={"schema":"hepta.gov02-validation.v1","base_commit":p["base"],"base_tree":p["tree"],"requested_unavailable_base":p["requested_base"],"python":sys.version,"commands":[],"success":False,"scientific_runs":0,"rust_test_runs":0,"formatter_runs":0,"commits_created":0,"github_refs_updated":0}
def digest(b):return hashlib.sha256(b).hexdigest()
def save(name,obj):(root/name).write_text(json.dumps(obj,indent=2,sort_keys=True)+"\n")
def stage(name):
    save("RUN_STAGE_04.json",{"stage":name,"base_commit":p["base"]})
    print(json.dumps({"stage":name}),flush=True)
def run(label,args,timeout=120,required=False):
    stage(label);outp=root/(label+".stdout");errp=root/(label+".stderr");t=time.monotonic()
    with outp.open("wb") as out,errp.open("wb") as err:
        try:rc=subprocess.run(args,cwd=repo,env=env,stdout=out,stderr=err,timeout=timeout).returncode
        except subprocess.TimeoutExpired:rc=124
    ob=outp.read_bytes();eb=errp.read_bytes()
    row={"label":label,"argv":args,"exit_code":rc,"seconds":time.monotonic()-t,"stdout":{"file":outp.name,"bytes":len(ob),"sha256":digest(ob)},"stderr":{"file":errp.name,"bytes":len(eb),"sha256":digest(eb)}}
    m=re.search(rb"Ran (\d+) tests in ([0-9.]+)s",eb)
    if m:row.update(tests=int(m[1]),unittest_seconds=float(m[2]))
    sk=re.search(rb"skipped=(\d+)",eb)
    if m:row["skipped"]=int(sk[1]) if sk else 0
    rec["commands"].append(row);save("RUN_PROGRESS_04.json",rec);print(json.dumps(row),flush=True)
    if required and rc:raise RuntimeError(label+" failed")
    return rc,ob
def snapshot(label):
    rows=[];manifest_rows=[];errors=[];total=0
    for manifest in p["manifests"]:
        path=manifest["path"];b=(repo/path).read_bytes()
        manifest_rows.append({"path":path,"bytes":len(b),"sha256":digest(b)})
        if digest(b)!=manifest["sha256"]:errors.append(path+": manifest digest")
        m=json.loads(b)
        if len(m["files"])!=manifest["entries"]:errors.append(path+": manifest entry count")
        if manifest.get("prior") and m.get("prior_publication_manifest_sha256")!=manifest["prior"]:errors.append(path+": downstream prior")
        for expected in m["files"]:
            f=repo/expected["path"];data=f.read_bytes();total+=1
            g=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
            row={"manifest":path,"path":expected["path"],"bytes":len(data),"sha256":digest(data),"git_blob_sha":g}
            if len(data)!=expected["bytes"] or row["sha256"]!=expected["sha256"]:errors.append(expected["path"]+": frozen bytes")
            remote=p["remote_pins"].get(expected["path"])
            if not remote or remote["git_blob_sha"]!=g or remote["bytes"]!=len(data):errors.append(expected["path"]+": remote 8062 blob identity")
            rows.append(row)
    src=[{"path":r["path"],"bytes":len((repo/r["path"]).read_bytes()),"sha256":digest((repo/r["path"]).read_bytes())} for r in p["sources"]]
    for actual,expected in zip(src,p["sources"]):
        if actual["sha256"]!=expected["sha256"]:errors.append(actual["path"]+": candidate digest")
    protected=[{"path":x,"sha256":digest((repo/x).read_bytes())} for x in p["protected_paths"]]
    snap={"schema":"hepta.gov02-pins.v1","label":label,"base_commit":p["base"],"remote_identity_commit":p["requested_base"],"entries":total,"manifest_records":manifest_rows,"file_records":rows,"candidate_sources":src,"protected_sources":protected,"errors":errors}
    save("PINS_"+label+"_04.json",snap)
    print(json.dumps({"stage":"pins_"+label,"entries":total,"errors":len(errors)}),flush=True)
    if total!=372 or errors:raise RuntimeError("pin/source validation failed")
    return snap
try:
    _,head=run("04_initial_head",["git","rev-parse","HEAD"],required=True)
    assert head.decode().strip()==p["base"]
    archive=root/"preformat_sources_03";archive.mkdir(exist_ok=False)
    ast_rows=[]
    for old,new in zip(p["old_sources"],p["sources"]):
        f=repo/old["path"];data=f.read_bytes()
        assert digest(data)==old["sha256"]
        (archive/f.name).write_bytes(data)
        same=ast.dump(ast.parse(data),include_attributes=False)==ast.dump(ast.parse(new["text"]),include_attributes=False)
        ast_rows.append({"path":old["path"],"old_sha256":old["sha256"],"formatted_sha256":new["sha256"],"ast_equal":same})
        assert same
    rec["format_ast_identity"]=ast_rows
    run("04_baseline_index",["git","reset","--","scripts/hepta-docs.py","scripts/hepta_legacy_documents.py","scripts/test_hepta_legacy_documents.py"],required=True)
    _,old_checker=run("04_baseline_checker",["git","show",p["base"]+":scripts/hepta-docs.py"],required=True)
    assert digest(old_checker)==p["checker_before"]
    (repo/"scripts/hepta-docs.py").write_bytes(old_checker)
    for old in p["old_sources"]:
        if old["path"]!="scripts/hepta-docs.py":(repo/old["path"]).unlink()
    _,clean=run("04_baseline_clean",["git","status","--porcelain"],required=True)
    assert not clean.strip()
    case_env=env.copy();env["PYTHONPATH"]=str(repo/"scripts")
    run("04_baseline_three_cases",[sys.executable,"-m","unittest","-v",
        "test_hepta_cognitive_migration_checkout.CognitiveMigrationCheckoutTests.test_unpinned_windows_checkout_reproduces_the_native_ci_failure",
        "test_hepta_lane_d_scope.LaneDTruthBoundaryTests.test_descriptive_caller_wording_does_not_mint_execution_or_block_read_only_source",
        "test_hepta_module_registry.ModuleRegistryTests.test_repository_drift_is_machine_readable"],timeout=180)
    env=case_env
    _,clean_after=run("04_baseline_clean_after",["git","status","--porcelain"],required=True)
    assert not clean_after.strip()
    for row in p["sources"]:
        data=row["text"].encode();assert digest(data)==row["sha256"]
        (repo/row["path"]).write_bytes(data)
    run("04_intent",["git","add","--intent-to-add","scripts/hepta_legacy_documents.py","scripts/test_hepta_legacy_documents.py"],required=True)
    before=snapshot("BEFORE")
    rec["before_pins_matched"]=before["entries"]
    run("04_full_python_ci",[sys.executable,"-m","unittest","discover","-v","-s","scripts","-p","test_hepta_*.py"],timeout=900)
    run("04_development",[sys.executable,"scripts/hepta-docs.py","verify","--profile","development"],timeout=180)
    run("04_diff_check",["git","diff","--check"])
    _,diff=run("04_candidate_diff",["git","diff","--binary","--full-index"],required=True)
    _,names=run("04_changed_paths",["git","diff","--name-only"],required=True)
    assert set(names.decode().splitlines())=={r["path"] for r in p["sources"]}
    _,untracked=run("04_untracked",["git","ls-files","--others","--exclude-standard"],required=True)
    rec["untracked_paths"]=untracked.decode().splitlines()
    _,head=run("04_head_after",["git","rev-parse","HEAD"],required=True)
    assert head.decode().strip()==p["base"]
    after=snapshot("AFTER");rec["after_pins_matched"]=after["entries"]
    for k in ("manifest_records","file_records","candidate_sources","protected_sources"):assert before[k]==after[k],k+" changed"
    rec["before_after_identity_equal"]=True
    rec["candidate_diff_sha256"]=digest(diff)
    rec["success"]=all(x["exit_code"]==0 for x in rec["commands"] if x["label"]!="04_baseline_three_cases") and not rec["untracked_paths"]
except Exception as e:
    rec["failure_type"]=type(e).__name__;rec["failure"]=str(e)
finally:
    save("VALIDATION_04.json",rec)
    stage("complete_success" if rec["success"] else "complete_failure")
    print(json.dumps({"success":rec["success"],"failure":rec.get("failure"),"before_pins_matched":rec.get("before_pins_matched"),"after_pins_matched":rec.get("after_pins_matched")}),flush=True)
sys.exit(0 if rec["success"] else 1)
