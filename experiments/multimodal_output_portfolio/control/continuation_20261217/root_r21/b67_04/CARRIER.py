"""B67-04-only native bounded-input gate on qualified R19+capture01; required private fmt."""
import hashlib,json,os,stat,sys,time
from pathlib import Path
START=time.monotonic()
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-b67-check-bounds-only-native-v1")
ORIGINAL=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-b67-capture-only-native-v1")
SCOPE="tools/hepta-engineering-control"
MAX_INPUT=256*1024
MAX_FILE=2*1024*1024
LOG_LIMIT=1024*1024
WORK_SECONDS=180
PUBLICATION_SECONDS=200
def need(ok,why):
    if not ok:raise ValueError(why)
def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
def canonical(value):return (json.dumps(value,indent=2,sort_keys=True,ensure_ascii=True)+"\n").encode()
def remaining():
    left=WORK_SECONDS-(time.monotonic()-START);need(left>0,"fixed work deadline");return left
def file_pin(path,limit=64*1024*1024):
    before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and not path.is_symlink() and before.st_size<=limit,"ordinary bounded file")
    sha=hashlib.sha256();git=hashlib.sha1(b"blob "+str(before.st_size).encode()+b"\0");count=0
    with path.open("rb") as handle:
        for block in iter(lambda:handle.read(1024*1024),b""):
            count+=len(block);sha.update(block);git.update(block)
    after=path.lstat()
    need(count==before.st_size and (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==
         (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns),"complete stable file")
    return {"bytes":count,"sha256":sha.hexdigest(),"git_blob":git.hexdigest()}
def expected(spec):return {key:spec[key] for key in ("bytes","sha256","git_blob")}
def verify(path,spec):
    got=file_pin(path);need(got==expected(spec),"exact fixed file "+str(path));return got
def read_regular(path,limit=MAX_FILE):
    before=file_pin(path,limit)
    with path.open("rb") as handle:raw=handle.read(limit+1)
    need(len(raw)<=limit and pin(raw)==before,"complete identical bounded read");return raw
def write_new(path,raw):
    need(ROOT in path.parents and len(raw)<=MAX_FILE,"private bounded output")
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    with path.open("xb") as handle:
        handle.write(raw);handle.flush();os.fsync(handle.fileno())
    need(read_regular(path)==raw,"whole output readback")
    return {"path":str(path.relative_to(ROOT)),**pin(raw)}
os.umask(0o077)
raw_input=sys.stdin.buffer.read(MAX_INPUT+1)
need(len(raw_input)<=MAX_INPUT and pin(raw_input)["sha256"]==sys.argv[1],"whole fixed input")
cfg=json.loads(raw_input)
need(cfg["schema"]=="hepta.B67.check-bounds-only.native-input.v1" and cfg["root"]==str(ROOT),"fixed input")
need(cfg["original_root"]==str(ORIGINAL),"fixed readonly original root")
need(cfg["limits"]=={"work_seconds":180,"publication_seconds":200,"H_timeout_seconds":210,
    "child_wall_seconds":30,"child_cpu_soft":60,"child_cpu_hard":61,"memory_bytes":536870912,
    "child_file_size":16777216,"child_open_files":256,"H_cpu_quota_percent":100,"H_nice":15},"fixed limits")
need(not ROOT.exists() and not ROOT.is_symlink(),"fresh root")
need(ROOT.parent.is_dir() and ROOT.parent.resolve()==ROOT.parent,"ordinary task parent")
space=os.statvfs(ROOT.parent)
need(space.f_bavail*space.f_frsize>=128*1024**2 and space.f_favail>=512,"private output capacity")
ROOT.mkdir(mode=0o700);(ROOT/"tmp").mkdir(mode=0o700)
os.environ.update(TMPDIR=str(ROOT/"tmp"),PYTHONDONTWRITEBYTECODE="1",PYTHONNOUSERSITE="1",
                  PYTHONHASHSEED="0",PATH="/usr/bin:/bin",LC_ALL="C",UV_OFFLINE="1")
for key in list(os.environ):
    if key.startswith("GIT_"):del os.environ[key]
os.environ.update(GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL=os.devnull,GIT_NO_REPLACE_OBJECTS="1",
                  GIT_NO_LAZY_FETCH="1",GIT_TERMINAL_PROMPT="0",GIT_OPTIONAL_LOCKS="0",
                  GIT_AUTHOR_DATE="2000-01-01T00:00:00Z",GIT_COMMITTER_DATE="2000-01-01T00:00:00Z")
sys.dont_write_bytecode=True
import resource,signal,subprocess,traceback
need(sys.platform=="linux" and os.name=="posix","Linux")
need(os.getuid()==os.geteuid() and os.geteuid()!=0,"ordinary nonroot")
need(hasattr(os,"WNOWAIT") and signal.getsignal(signal.SIGCHLD)==signal.SIG_DFL,"owned child discipline")
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
write_new(ROOT/"INPUT.json",raw_input)
commands=[];exit_code=1
result={"schema":"hepta.B67.check-bounds-only.native-result.v1","input":pin(raw_input),"commands":commands,
    "source_context":cfg["source_context"],"product_gate_complete":False,"old_positive_confirmed":False,
    "old3_semantic_confirmed":False,"after11_confirmed":False,"required_fmt_confirmed":False,
    "formatted_equal_tested":False,"ROOT_acceptance_pending":True,"no_bubblewrap_requested":True,
    "unqualified_06_05_products_loaded":False,"new_training":0,"strong_sandbox_qualified":False,
    "fixture_scope":"exact qualified R19+capture01 dependency closure; only three04 product files and one11-test module differ"}
def tool_state(requested):
    resolved=Path(requested).resolve(strict=True);info=resolved.stat()
    need(os.access(resolved,os.X_OK),"executable tool")
    return {"requested":requested,"resolved":str(resolved),"mode":stat.S_IMODE(info.st_mode),
            "uid":info.st_uid,"gid":info.st_gid,**file_pin(resolved)}
def child_limits():
    for name,s,h in (("RLIMIT_AS",536870912,536870912),("RLIMIT_CPU",60,61),
                    ("RLIMIT_FSIZE",16777216,16777216),("RLIMIT_NOFILE",256,256),("RLIMIT_CORE",0,0)):
        index=getattr(resource,name);cs,ch=resource.getrlimit(index)
        hard=h if ch==resource.RLIM_INFINITY else min(h,ch);soft=min(s,hard)
        if cs!=resource.RLIM_INFINITY:soft=min(soft,cs)
        resource.setrlimit(index,(soft,hard))

def capture(label,argv,cwd,timeout=30,environment=None):
    remaining();started=time.monotonic();process=None;owned=True
    outpath=ROOT/(label+".stdout");errpath=ROOT/(label+".stderr")
    row={"label":label,"argv":argv,"cwd":str(cwd),"timeout_seconds":timeout,
         "timed_out":False,"output_limit_exceeded":False,"issue":None,"returncode":None}
    commands.append(row)
    with outpath.open("xb") as out,errpath.open("xb") as err:
        try:
            process=subprocess.Popen(argv,cwd=cwd,env=os.environ if environment is None else environment,
                stdin=subprocess.DEVNULL,stdout=out,stderr=err,start_new_session=True,preexec_fn=child_limits)
            deadline=min(START+WORK_SECONDS,started+timeout)
            while True:
                ended=os.waitid(os.P_PID,process.pid,os.WEXITED|os.WNOHANG|os.WNOWAIT)
                if any(os.fstat(handle.fileno()).st_size>LOG_LIMIT for handle in (out,err)):
                    row["output_limit_exceeded"]=True;break
                if ended is not None:break
                if time.monotonic()>=deadline:row["timed_out"]=True;break
                time.sleep(0.01)
        except ChildProcessError as error:
            owned=False;row["issue"]={"type":type(error).__name__,"message":str(error)}
        except Exception as error:
            row["issue"]={"type":type(error).__name__,"message":str(error)}
        finally:
            if process is not None and owned:
                try:os.killpg(process.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                row["returncode"]=process.wait(timeout=3)
    row["wall_seconds"]=time.monotonic()-started
    row["stdout"]={"path":outpath.name,**file_pin(outpath,MAX_FILE)}
    row["stderr"]={"path":errpath.name,**file_pin(errpath,MAX_FILE)}
    need(not row["issue"] and not row["timed_out"] and not row["output_limit_exceeded"],"complete bounded command "+label)
    return row["returncode"],read_regular(outpath),read_regular(errpath)
def git(*args):
    argv=["/usr/bin/git","-c","core.hooksPath=/dev/null","-c","commit.gpgsign=false",
          "-c","core.autocrlf=false","-c","core.fsmonitor=false","-c","maintenance.auto=false",
          "-c","gc.auto=0","-c","user.name=Hepta Native Fixture",
          "-c","user.email=native-fixture@example.invalid","-C",str(ROOT/"after"),*args]
    rc,out,err=capture("git_"+str(len(commands)).zfill(3),argv,ROOT,15)
    need(rc==0,"private fixture Git command");return out
def changed_paths():
    changed=git("diff","--name-only","--no-renames","-z","HEAD","--").split(b"\0")
    new=git("ls-files","--others","--exclude-standard","-z").split(b"\0")
    return sorted(value.decode() for value in set(changed+new) if value)
def source_state(arm):
    return [{"path":row["path"],**verify(ROOT/arm/row["path"],row)} for row in cfg["expected_sources"][arm]]
def apply_payload(arm,row):
    path=ROOT/arm/row["path"]
    if row["new"]:need(not path.exists() and not path.is_symlink(),"new payload absent")
    else:verify(path,row["before"])
    raw=row["content"].encode();need(pin(raw)==expected(row),"full fixed payload")
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    with path.open("xb" if row["new"] else "wb") as handle:
        handle.write(raw);handle.flush();os.fsync(handle.fileno())
    verify(path,row)
def run_tests(label):
    arm="after" if label=="after" else "control"
    rc,out,err=capture(label,["/usr/bin/python3","-I","-B",str(ROOT/"WORKER.py"),str(ROOT),label,
        pin(raw_input)["sha256"]],ROOT/arm/SCOPE)
    report=json.loads(read_regular(ROOT/(label+".RESULT.json")))
    plan=cfg["plans"][label];ids=plan["tests"]
    need(rc==plan["exit_code"]==report["worker_exit_code"],"actual required worker exit")
    need(report["input_sha256"]==pin(raw_input)["sha256"] and report["label"]==label,"worker binding")
    need(report["selected_test_ids"]==ids and report["collected_test_ids"]==cfg["all_ids"][arm],"exact selected/collected tests")
    need(report["testsRun"]==len(ids),"exact count")
    need(report["errors"]==report["skips"]==report["expected_failures"]==report["unexpected_successes"]==0,"no errors/skips")
    need([row["id"] for row in report["events"] if row["event"]=="start"]==ids,"all tests really started")
    need([row["id"] for row in report["events"] if row["event"]=="stop"]==ids,"all tests really stopped")
    return report

try:
    remaining()
    original_result=json.loads(read_regular(ORIGINAL/"RESULT.json"))
    verify(ORIGINAL/"RESULT.json",cfg["original_RESULT"])
    need(cfg["source_context"]["R19_commit"]=="f6d5c02486119978e146d2bfaa59567c45fba503","fixed R19")
    result["tools_before"]={path:tool_state(path) for path in cfg["tools"]}
    need(result["tools_before"]==cfg["tools"],"fixed actual tools")
    need(Path(sys.executable).resolve()==Path(cfg["tools"]["/usr/bin/python3"]["resolved"]),"running fixed interpreter")
    need(original_result["product_gate_complete"] and original_result["after14_confirmed"] and
         original_result["required_fmt_confirmed"] and original_result["formatted_equal_tested"],"qualified original01 evidence")
    need(original_result["unqualified_04_06_05_products_loaded"] is False,"original01 has no unqualified dependency")
    original_metadata={row["path"]:expected(row) for row in original_result["after_fmt"]["after"]}
    original_metadata.update({row["path"]:original_result["original_after"][row["path"]] for row in cfg["support"]})
    result["original_before"]={}
    for row in cfg["baseline_sources"]+cfg["support"]:
        need(expected(row)==original_metadata[row["path"]],"original accepted source metadata")
        result["original_before"][row["path"]]=verify(ORIGINAL/"after"/row["path"],row)
    need(len(cfg["baseline_sources"])==26 and len(cfg["support"])==4 and len(cfg["payloads"])==4,"fixed source counts")
    for arm in ("control","after"):
        for row in cfg["baseline_sources"]:
            write_new(ROOT/arm/row["path"],read_regular(ORIGINAL/"after"/row["path"]))
    for row in cfg["support"]:
        write_new(ROOT/"after"/row["path"],read_regular(ORIGINAL/"after"/row["path"]))
    (ROOT/"after"/"codex-rs").mkdir(mode=0o700)
    git("init","--quiet","--template=","--initial-branch=fixture")
    git("add","--all")
    git("commit","--quiet","-m","exact qualified R19 plus capture01 source and formatter subset")
    result["fixture_baseline_commit"]=git("rev-parse","HEAD").decode().strip()
    result["fixture_baseline_tree"]=git("rev-parse","HEAD^{tree}").decode().strip()
    need(git("status","--porcelain=v1","--untracked-files=all")==b"","clean private baseline")
    for row in cfg["payloads"]:apply_payload("after",row)
    bounds_test=next(row for row in cfg["payloads"] if row["path"].endswith("/test_check_input_bounds.py"))
    apply_payload("control",bounds_test)
    worker=cfg["worker"]["content"].encode()
    need(pin(worker)==expected(cfg["worker"]),"fixed worker source")
    write_new(ROOT/"WORKER.py",worker)
    result["source_before"]={arm:source_state(arm) for arm in ("control","after")}
    result["syntax_compiled"]=[]
    for arm in ("control","after"):
        for row in cfg["expected_sources"][arm]:
            if row["path"].endswith(".py"):
                path=ROOT/arm/row["path"];compile(read_regular(path),str(path),"exec",dont_inherit=True)
                result["syntax_compiled"].append(str(path.relative_to(ROOT)))
    compile(worker,str(ROOT/"WORKER.py"),"exec",dont_inherit=True)
    result["changed_before_tests"]=changed_paths()
    need(result["changed_before_tests"]==sorted(row["path"] for row in cfg["payloads"]),"exact four real changed paths")
    positive=run_tests("old_positive")
    need(positive["wasSuccessful"] is True and positive["successes"]==2 and positive["failures"]==0,
         "old two finite compatibility passes")
    need(positive["actual_input_counter_observations"]==cfg["counter_observations"]["old_positive"],
         "old positive observation identities")
    need(not positive["unexpected_process_start_attempts"] and not positive["unexpected_sandbox_admission_attempts"],
         "old positive only expected entry boundaries")
    result["old_positive"]=positive;result["old_positive_confirmed"]=True
    negative=run_tests("old_negative")
    failures=[row for row in negative["events"] if row["event"]=="failure"]
    need(negative["wasSuccessful"] is False and negative["successes"]==0 and negative["failures"]==3 and len(failures)==3,
         "old3 actual failures")
    need([row["id"] for row in failures]==cfg["plans"]["old_negative"]["tests"],"exact three negative IDs")
    need(all(row["exception_type"]=="AssertionError" and
             row["exception_message"]==cfg["negative_witnesses"][row["id"]] for row in failures),
         "three exact finite input counterexample witnesses")
    need(negative["actual_input_counter_observations"]==cfg["counter_observations"]["old_negative"],
         "old actual outer66 inner258 observations")
    need(not negative["unexpected_process_start_attempts"] and not negative["unexpected_sandbox_admission_attempts"],
         "old counterexamples never reach sandbox or process startup")
    result["old_negative"]=negative;result["old3_semantic_confirmed"]=True
    after=run_tests("after")
    need(after["wasSuccessful"] is True and after["successes"]==11 and after["failures"]==0,"after11 real passes")
    need(after["actual_input_counter_observations"]==cfg["counter_observations"]["after"],
         "after exact outer65 inner257 and zero-read oversized inputs")
    need(not after["unexpected_process_start_attempts"] and not after["unexpected_sandbox_admission_attempts"],
         "after input gate never launches sandbox or candidate")
    result["after"]=after;result["after11_confirmed"]=True
    result["after_tests"]={arm:source_state(arm) for arm in ("control","after")}
    need(result["after_tests"]==result["source_before"],"test source identity unchanged")
    need(changed_paths()==result["changed_before_tests"],"tests introduced no source drift")
    formatter_env={**os.environ,"PATH":str(Path(cfg["formatter_uv"]).parent)+os.pathsep+
                   "/usr/bin:/bin:/home/qian-qi/.cargo/bin:/home/qian-qi/.local/bin"}
    rc,out,err=capture("required_fmt",["/home/qian-qi/.cargo/bin/just","fmt"],
        ROOT/"after"/"codex-rs",30,formatter_env)
    result["format_exit_code"]=rc
    result["formatted_sources"]=[]
    for row in cfg["payloads"]:
        result["formatted_sources"].append(write_new(ROOT/"formatted"/row["path"],
            read_regular(ROOT/"after"/row["path"])))
    need(rc==0,"required codex-rs just fmt exit")
    result["after_fmt"]={arm:source_state(arm) for arm in ("control","after")}
    need(result["after_fmt"]==result["after_tests"],"formatted bytes exactly equal tested bytes; no retest")
    need(changed_paths()==result["changed_before_tests"],"formatter preserved exact four changed paths")
    for row in cfg["support"]:verify(ROOT/"after"/row["path"],row)
    result["required_fmt_confirmed"]=True;result["formatted_equal_tested"]=True
    result["format_scope"]="actual default changed-file just fmt; tools paths outside current formatter groups"
    result["original_after"]={row["path"]:verify(ORIGINAL/"after"/row["path"],row)
        for row in cfg["baseline_sources"]+cfg["support"]}
    need(result["original_after"]==result["original_before"],"readonly original sources unchanged")
    verify(ORIGINAL/"RESULT.json",cfg["original_RESULT"])
    result["tools_after"]={path:tool_state(path) for path in cfg["tools"]}
    need(result["tools_after"]==result["tools_before"],"fixed tools unchanged")
    remaining();result["product_gate_complete"]=True;exit_code=0
except Exception as error:
    result["error"]={"type":type(error).__name__,"message":str(error)}
    write_new(ROOT/"carrier.stderr",traceback.format_exc().encode())
finally:
    result["exit_code"]=exit_code;result["wall_seconds_before_publication"]=time.monotonic()-START
    if result["wall_seconds_before_publication"]>WORK_SECONDS:
        result["product_gate_complete"]=False;result["exit_code"]=exit_code=1
    result_pin=write_new(ROOT/"RESULT.json",canonical(result))
    paths=[path for path in ROOT.iterdir() if path.is_file() and not path.is_symlink()]
    formatted=ROOT/"formatted"
    if formatted.exists():paths.extend(path for path in formatted.rglob("*") if path.is_file())
    files=[]
    for path in sorted(paths):
        need(not path.is_symlink(),"ordinary published output")
        files.append({"path":str(path.relative_to(ROOT)),**file_pin(path,MAX_FILE)})
    manifest={"schema":"hepta.B67.check-bounds-only.native-manifest.v1","files":files,
        "output_total_bytes":sum(row["bytes"] for row in files),
        "publication_wall_seconds":time.monotonic()-START,"product_gate_complete":result["product_gate_complete"],
        "source_checkouts":"Bound by complete fixed per-file before/after records; private .git objects are not published",
        "strong_sandbox_qualified":False}
    need(len(files)<=128 and manifest["output_total_bytes"]<=12*1024**2,"bounded complete output")
    need(manifest["publication_wall_seconds"]<=PUBLICATION_SECONDS,"bounded publication")
    manifest_pin=write_new(ROOT/"MANIFEST.json",canonical(manifest))
    print(json.dumps({"root":str(ROOT),"result":result_pin,"manifest":manifest_pin,
          "product_gate_complete":result["product_gate_complete"],"exit_code":exit_code},sort_keys=True),flush=True)
sys.exit(exit_code)
