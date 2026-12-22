"""Required R23 formatting of exact changed source paths; no tests."""
import base64,hashlib,json,os,stat,sys,time,zlib
from pathlib import Path
START=time.monotonic()
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-r23-final-format-v1")
MAX_INPUT=2*1024*1024
MAX_FILE=2*1024*1024
LOG_LIMIT=1024*1024
WORK_SECONDS=80
PUBLICATION_SECONDS=95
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
need(len(sys.argv)==3,"fixed raw and transport identities")
transport=sys.stdin.buffer.read(1024*1024+1)
need(len(transport)<=1024*1024 and pin(transport)["sha256"]==sys.argv[2],"complete bounded transport")
packed=base64.b64decode(transport,validate=True)
need(len(packed)<=1024*1024,"bounded compressed input")
decoder=zlib.decompressobj(-15)
raw_input=decoder.decompress(packed,MAX_INPUT+1)
need(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,"one complete compressed stream")
need(len(raw_input)<=MAX_INPUT and pin(raw_input)["sha256"]==sys.argv[1],"complete fixed R23 input")
cfg=json.loads(raw_input)
need(cfg["schema"]=="hepta.r23.required-format.input.v1" and cfg["root"]==str(ROOT),"fixed input scope")
need(not ROOT.exists() and not ROOT.is_symlink(),"fresh own task root")
need(ROOT.parent.is_dir() and ROOT.parent.resolve()==ROOT.parent,"ordinary parent")
space=os.statvfs(ROOT.parent)
need(space.f_bavail*space.f_frsize>=64*1024**2 and space.f_favail>=256,"bounded fixture space")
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
write_new(ROOT/"TRANSPORT.b64",transport)
commands=[];exit_code=1
result={"schema":"hepta.r23.required-format.result.v1","input":pin(raw_input),"commands":commands,
    "tests_run":0,"required_fmt_complete":False,"exact_changed_source_bytes_preserved":False,
    "baseline_commit":cfg["baseline_commit"],"scope":cfg["scope"]}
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
          "-c","user.email=native-fixture@example.invalid","-C",str(ROOT/"repo"),*args]
    rc,out,err=capture("git_"+str(len(commands)).zfill(3),argv,ROOT,15)
    need(rc==0,"private fixture Git command");return out
def changed_paths():
    changed=git("diff","--name-only","--no-renames","-z","HEAD","--").split(b"\0")
    new=git("ls-files","--others","--exclude-standard","-z").split(b"\0")
    return sorted(value.decode() for value in set(changed+new) if value)

try:
    remaining()
    result["tools_before"]={path:tool_state(path) for path in cfg["tools"]}
    need(result["tools_before"]==cfg["tools"],"fixed actual format tools")
    need(Path(sys.executable).resolve()==Path(cfg["tools"]["/usr/bin/python3"]["resolved"]),"fixed interpreter")
    need(len(cfg["baseline"])<=16 and len(cfg["changes"])<=128,"fixed bounded fixture")
    for row in cfg["baseline"]:
        raw=row["content"].encode();need(pin(raw)==expected(row),"baseline full identity")
        write_new(ROOT/"repo"/row["path"],raw)
    (ROOT/"repo"/"codex-rs").mkdir(mode=0o700)
    git("init","--quiet","--template=","--initial-branch=fixture")
    git("add","--all");git("commit","--quiet","-m","R23 exact formatter and source preimages")
    result["fixture_baseline_commit"]=git("rev-parse","HEAD").decode().strip()
    result["fixture_baseline_tree"]=git("rev-parse","HEAD^{tree}").decode().strip()
    need(git("status","--porcelain=v1","--untracked-files=all")==b"","clean baseline")
    for row in cfg["changes"]:
        path=ROOT/"repo"/row["path"]
        need(row["path"] and not row["path"].startswith("/") and ".." not in Path(row["path"]).parts,"ordinary relative path")
        if row["before"] is None:need(not path.exists() and not path.is_symlink(),"new source absent")
        else:verify(path,row["before"])
        raw=row["content"].encode();need(pin(raw)==expected(row),"exact changed bytes")
        path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        with path.open("xb" if row["before"] is None else "wb") as handle:
            handle.write(raw);handle.flush();os.fsync(handle.fileno())
    result["before_fmt"]={row["path"]:verify(ROOT/"repo"/row["path"],row) for row in cfg["changes"]}
    result["changed_before_fmt"]=changed_paths()
    need(result["changed_before_fmt"]==sorted(row["path"] for row in cfg["changes"]),"complete changed source paths")
    formatter_env={**os.environ,"PATH":str(Path(cfg["formatter_uv"]).parent)+os.pathsep+
        "/usr/bin:/bin:/home/qian-qi/.cargo/bin:/home/qian-qi/.local/bin"}
    rc,out,err=capture("required_fmt",["/home/qian-qi/.cargo/bin/just","fmt"],ROOT/"repo"/"codex-rs",30,formatter_env)
    result["format_exit_code"]=rc
    need(rc==0,"actual required just fmt")
    result["after_fmt"]={row["path"]:verify(ROOT/"repo"/row["path"],row) for row in cfg["changes"]}
    need(result["after_fmt"]==result["before_fmt"],"all source bytes remain exact")
    result["changed_after_fmt"]=changed_paths()
    need(result["changed_after_fmt"]==result["changed_before_fmt"],"same complete source paths")
    result["tools_after"]={path:tool_state(path) for path in cfg["tools"]}
    need(result["tools_after"]==result["tools_before"],"actual tools unchanged")
    result["required_fmt_complete"]=True;result["exact_changed_source_bytes_preserved"]=True
    remaining();exit_code=0
except Exception as error:
    result["error"]={"type":type(error).__name__,"message":str(error)}
    write_new(ROOT/"carrier.stderr",traceback.format_exc().encode())
finally:
    result["exit_code"]=exit_code;result["wall_seconds_before_publication"]=time.monotonic()-START
    if result["wall_seconds_before_publication"]>WORK_SECONDS:
        result["required_fmt_complete"]=False;result["exit_code"]=exit_code=1
    result_pin=write_new(ROOT/"RESULT.json",canonical(result))
    files=[{"path":path.name,**file_pin(path,MAX_FILE)} for path in sorted(ROOT.iterdir()) if path.is_file() and not path.is_symlink()]
    manifest={"schema":"hepta.r23.required-format.manifest.v1","files":files,
        "output_total_bytes":sum(row["bytes"] for row in files),"tests_run":0,
        "publication_wall_seconds":time.monotonic()-START,"required_fmt_complete":result["required_fmt_complete"]}
    need(len(files)<=64 and manifest["output_total_bytes"]<=4*1024**2,"complete bounded publication")
    need(manifest["publication_wall_seconds"]<=PUBLICATION_SECONDS,"publication deadline")
    manifest_pin=write_new(ROOT/"MANIFEST.json",canonical(manifest))
    print(json.dumps({"root":str(ROOT),"result":result_pin,"manifest":manifest_pin,"exit_code":exit_code},sort_keys=True),flush=True)
sys.exit(exit_code)
