import hashlib,json,os,pathlib,re,resource,subprocess,sys,time,traceback
START=time.monotonic()
ROOT=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-b65-marker-native-v2")
def need(ok,why):
    if not ok: raise ValueError(why)
def digest(raw): return hashlib.sha256(raw).hexdigest()
def canonical(obj): return (json.dumps(obj,sort_keys=True,indent=2)+"\n").encode()
os.umask(0o077)
raw=sys.stdin.buffer.read(1048577)
need(len(raw)<=1048576 and digest(raw)==sys.argv[1],"whole frozen INPUT")
cfg=json.loads(raw);need(cfg["root"]==str(ROOT) and not ROOT.exists(),"fresh unique root")
ROOT.mkdir(mode=0o700);(ROOT/"tmp").mkdir(mode=0o700)
(ROOT/"INPUT.json").write_bytes(raw)
os.environ["TMPDIR"]=str(ROOT/"tmp")
os.environ["PYTHONDONTWRITEBYTECODE"]="1"
os.environ["UV_OFFLINE"]="1"
os.environ["PATH"]="/home/qian-qi/.cargo/bin:/home/qian-qi/.local/bin:/usr/bin:/bin"
for k in list(os.environ):
    if k.startswith("GIT_"): del os.environ[k]
os.environ.update(GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL="/dev/null",GIT_NO_REPLACE_OBJECTS="1",GIT_NO_LAZY_FETCH="1",GIT_TERMINAL_PROMPT="0",GIT_OPTIONAL_LOCKS="0")
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
resource.setrlimit(resource.RLIMIT_CPU,(330,331))
SRC=pathlib.Path(cfg["source_repo"])
rows=[];result={"schema":"b65-06-native-result.v1","input_sha256":digest(raw),"base_commit":cfg["base_commit"],"base_tree":cfg["base_tree"],"current_research_commit":cfg["current_research_commit"],"scope":cfg["scope"],"commands":rows,"product_gate_complete":False}
def capture(label,args,cwd,limit=120):
    left=350-(time.monotonic()-START);need(left>1,"fixed 350s work deadline")
    begin=time.monotonic()
    with (ROOT/(label+".stdout")).open("xb") as so,(ROOT/(label+".stderr")).open("xb") as se:
        p=subprocess.run(args,cwd=cwd,env=os.environ,stdout=so,stderr=se,timeout=min(limit,left))
    stdout=(ROOT/(label+".stdout")).read_bytes();stderr=(ROOT/(label+".stderr")).read_bytes()
    need(len(stdout)<=4194304 and len(stderr)<=4194304,"bounded whole logs")
    row={"name":label,"args":args,"cwd":str(cwd),"exit_code":p.returncode,"wall_seconds":time.monotonic()-begin,"stdout":{"name":label+".stdout","bytes":len(stdout),"sha256":digest(stdout)},"stderr":{"name":label+".stderr","bytes":len(stderr),"sha256":digest(stderr)}}
    rows.append(row);return p.returncode,stdout.decode("utf-8"),stderr.decode("utf-8")
def git(cwd,*args):
    p=subprocess.run(["/usr/bin/git","-c","core.hooksPath=/dev/null",*args],cwd=cwd,env=os.environ,capture_output=True,text=True,timeout=20)
    need(p.returncode==0,"git check: "+repr(args)+p.stderr[-1000:])
    return p.stdout.strip()
def file_pin(path):
    raw=path.read_bytes();return {"bytes":len(raw),"sha256":digest(raw)}
def verify_pin(path,pin):
    need(path.is_file() and not path.is_symlink() and path.stat().st_nlink==1,"ordinary pinned file")
    got=file_pin(path);need(got["bytes"]==pin["bytes"] and got["sha256"]==pin["sha256"],"complete pin "+str(path));return got
def source_state():
    pins={p["path"]:verify_pin(SRC/p["path"],p) for p in cfg["support"]}
    pins["scripts/hepta-implementation-maps.py"]=verify_pin(SRC/"scripts/hepta-implementation-maps.py",cfg["preimage"])
    need(not (SRC/"scripts/test_hepta_closed_world_evidence.py").exists(),"new test absent original")
    return {"head":git(SRC,"rev-parse","HEAD"),"tree":git(SRC,"rev-parse","HEAD^{tree}"),"status":git(SRC,"status","--porcelain=v1"),"pins":pins}
code=1
try:
    before=source_state();result["source_before"]=before
    need(before["head"]==cfg["base_commit"] and before["tree"]==cfg["base_tree"] and not before["status"],"original fixed clean base")
    for name in ("control","after"):
        target=ROOT/name
        rc,so,se=capture("clone_"+name,["/usr/bin/git","-c","core.hooksPath=/dev/null","clone","--shared","--no-checkout",str(SRC),str(target)],ROOT,50)
        need(rc==0,"clone exact base")
        rc,so,se=capture("checkout_"+name,["/usr/bin/git","-c","core.hooksPath=/dev/null","checkout","--detach",cfg["base_commit"]],target,60)
        need(rc==0 and git(target,"rev-parse","HEAD^{tree}")==cfg["base_tree"],"exact base checkout")
        for p in cfg["support"]: verify_pin(target/p["path"],p)
        verify_pin(target/"scripts/hepta-implementation-maps.py",cfg["preimage"])
        need(not (target/"scripts/test_hepta_closed_world_evidence.py").exists(),"new test absent before stage")
        for f in cfg["files"]:
            if name=="control" and f["path"]=="scripts/hepta-implementation-maps.py": continue
            body=f["content"].encode();need(len(body)==f["bytes"] and digest(body)==f["sha256"],"frozen product bytes")
            path=target/f["path"]
            if f["path"].endswith("test_hepta_closed_world_evidence.py"):
                with path.open("xb") as out: out.write(body)
                path.chmod(0o644)
            else: path.write_bytes(body)
            verify_pin(path,f)
    control=ROOT/"control";after=ROOT/"after"
    rc,so,se=capture("old_control",["/usr/bin/python3","-B","-m","unittest","-v","test_hepta_closed_world_evidence"],control/"scripts",80)
    text=so+se
    need(rc==1 and re.search(r"Ran 3 tests\b",text) and "FAILED (failures=3)" in text and text.count("AssertionError: SystemExit not raised")==3 and "ERROR:" not in text and "skipped=" not in text,"all three specific expected old-code failures")
    result["old_control_expected_three_assertion_failures"]=True
    modules=["test_hepta_closed_world_evidence","test_hepta_implementation_maps","test_hepta_implementation_identity","test_hepta_implementation_git_environment"]
    rc,so,se=capture("candidate_tests",["/usr/bin/python3","-B","-m","unittest","-v",*modules],after/"scripts",160)
    text=so+se
    need(rc==0 and re.search(r"Ran 116 tests\b",text) and re.search(r"^OK$",text,re.M) and len(re.findall(r"\.\.\. ok$",text,re.M))==116 and "skipped=" not in text,"all116 actual tests no skips")
    result["candidate_tests"]={"run":116,"failures":0,"errors":0,"skips":0}
    result["tested_files"]={f["path"]:verify_pin(after/f["path"],f) for f in cfg["files"]}
    rc,so,se=capture("required_fmt",["/home/qian-qi/.cargo/bin/just","fmt"],after/"codex-rs",90)
    result["format_exit_code"]=rc;need(rc==0,"required just fmt")
    result["formatted_files"]={f["path"]:file_pin(after/f["path"]) for f in cfg["files"]}
    result["formatted_equal_tested"]=result["formatted_files"]==result["tested_files"]
    for f in cfg["files"]:
        p=ROOT/"formatted"/f["path"];p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((after/f["path"]).read_bytes())
    result["after_status"]=git(after,"status","--porcelain=v1")
    result["source_after"]=source_state();need(result["source_after"]==before,"original source exact after")
    result["product_gate_complete"]=bool(result["formatted_equal_tested"]);code=0
except Exception as err:
    result["error"]={"type":type(err).__name__,"message":str(err),"traceback":traceback.format_exc()}
    try: result["source_after"]=source_state()
    except Exception as err2: result["source_after_error"]=repr(err2)
finally:
    result.update(exit_code=code,elapsed_seconds=time.monotonic()-START,process_cpu_seconds=time.process_time(),peak_parent_RSS_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
    data=canonical(result);(ROOT/"RESULT.json").write_bytes(data)
    print(json.dumps({"schema":"b65-06-native-publication.v1","exit_code":code,"product_gate_complete":result["product_gate_complete"],"result":{"path":str(ROOT/"RESULT.json"),"bytes":len(data),"sha256":digest(data)},"error":result.get("error",{}).get("message")}),flush=True)
raise SystemExit(code)
