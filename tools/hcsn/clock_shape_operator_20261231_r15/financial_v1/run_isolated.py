"""R15 financial source/data supervisor; one owned worker, no replay."""
import os,sys,time,signal,resource
_ENTRY=time.monotonic()
_ORIGIN=float(os.environ.get("HCSN_R15F_ENTRY_MONOTONIC",str(_ENTRY)))
_IS_WORKER="--worker" in sys.argv
_REMAINING=240-(time.monotonic()-_ORIGIN)
if not 0<_REMAINING<=240:raise RuntimeError("Expired or invalid outer entry clock")
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM})
signal.setitimer(signal.ITIMER_REAL,min(_REMAINING,180 if _IS_WORKER else 240))
_MIB=1<<20
_SOFT=(768 if _IS_WORKER else 256)*_MIB
_HARD=resource.getrlimit(resource.RLIMIT_AS)[1]
if _HARD!=resource.RLIM_INFINITY and _HARD<768*_MIB:
    raise RuntimeError("Inherited AS hard limit cannot admit registered worker")
resource.setrlimit(resource.RLIMIT_AS,(_SOFT,_SOFT if _IS_WORKER else _HARD))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
_ALLOWED=os.sched_getaffinity(0)
_CPU=int(os.environ.get("HCSN_R15F_CPU",str(min(_ALLOWED))))
if _CPU not in _ALLOWED:raise RuntimeError("CPU outside inherited affinity")
os.sched_setaffinity(0,{_CPU})
os.environ["HCSN_R15F_CPU"]=str(_CPU)
os.environ["HCSN_R15F_ENTRY_MONOTONIC"]=repr(_ORIGIN)
for _key in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[_key]="1"
os.environ["PYTHONDONTWRITEBYTECODE"]="1"
import argparse,ctypes,hashlib,json,runpy,stat,subprocess,traceback,uuid,zipfile
from pathlib import Path
REQUEST="hcsn-r15-financial-five-moment-20261231-v1"
SCIENCE_COMMIT="7883ea30eff7ac4b747c76b915f725e2df631d3b"
MANIFEST_COMMIT="4b141a8ebc9970b5ea700fe4d8b69dd658c14296"
DIRECTORY="tools/hcsn/clock_shape_operator_20261231_r15/financial_v1"
SCIENCE_MANIFEST_SHA="c8a5193fb86e83b8423a0c958a320f7d59ac6f1c112c18e4e44238d721bdc081"
QUALIFIER_SHA="1989317b551499e98c72866369a8b2e53cca0da6fb551f262d634f373c595bcb"
PARENT_AS=256*_MIB
WORKER_AS=768*_MIB
PARENT_CPU=(60,65)
WORKER_CPU=(150,155)
FILE_MAX=3*_MIB
RAW_MAX=31*_MIB
ARCHIVE_MAX=31*_MIB
ARCHIVE_PARTS=12
READY_SECONDS=30
WORKER_SECONDS=180
WORKER_CUTOFF=210
OUTER_SECONDS=240
EXPECTED_CHECKS=("source_and_resource_preflight","four_fixed_input_identities",
"saved_model_and_DOMAIN_premises","two_integer_fraction_polynomial_controls",
"three_constant_closed_moment_controls","financial_five_moment_field",
"saved_R11_m0_V00_compatibility","three_inverses_and_eighteen_actual_fields",
"exact_registered_operation_counts","stored_fields_final_identities","full_journal_and_output_budget",
"source_and_input_postflight","scientific_120_seconds")
_OWNED_WORK=None
_LIBC=ctypes.CDLL(None,use_errno=True)
_LIBC.prctl.argtypes=(ctypes.c_int,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong)
_LIBC.prctl.restype=ctypes.c_int
def need(ok,message):
    if not ok:raise RuntimeError(message)
def ident(path):
    h=hashlib.sha256();size=0
    with Path(path).open("rb") as stream:
        for body in iter(lambda:stream.read(65536),b""):
            size+=len(body);h.update(body)
    return {"bytes":size,"sha256":h.hexdigest()}
def strict(raw):
    def pairs(items):
        out={}
        for key,value in items:
            need(key not in out,"Duplicate JSON key");out[key]=value
        return out
    def bad(value):raise ValueError("Nonfinite JSON "+value)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)
def write(path,value):
    path=Path(path);tmp=path.with_name(path.name+".pending")
    body=(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    need(len(body)<FILE_MAX,"Wrapper record size")
    with tmp.open("xb") as stream:
        need(stream.write(body)==len(body),"Full wrapper write")
        stream.flush();os.fsync(stream.fileno())
    os.replace(tmp,path)
    need(ident(path)=={"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest()},"Wrapper readback")
def process_identity(pid):
    values=Path("/proc/%d/stat"%pid).read_text().rsplit(")",1)[1].split()
    return {"pid":int(pid),"ppid":int(values[1]),"pgid":os.getpgid(pid),"start_ticks":int(values[19])}
def owned_identity(child,parent):
    need(process_identity(os.getpid())==parent,"Same owning parent")
    found=process_identity(child.pid)
    need(found["ppid"]==parent["pid"] and found["pgid"]==child.pid,"Direct session-leader worker")
    return found
def memory():
    out={}
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith(("VmSize:","VmRSS:","VmPeak:")):
            key,value=line.split(":",1);out[key+"_bytes"]=int(value.split()[0])*1024
    out["max_rss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    return out
def threads():
    rows={}
    for item in Path("/proc/self/task").iterdir():
        try:
            os.sched_setaffinity(int(item.name),{_CPU})
            rows[item.name]=sorted(os.sched_getaffinity(int(item.name)))
        except ProcessLookupError:pass
    need(rows and all(v==[_CPU] for v in rows.values()),"Owned threads use one CPU")
    return rows
def resources():
    return {"identity":process_identity(os.getpid()),"thread_affinities":threads(),
        "rlimit_as":list(resource.getrlimit(resource.RLIMIT_AS)),
        "rlimit_cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),
        "rlimit_fsize":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
        "memory":memory(),"entry_elapsed":time.monotonic()-_ORIGIN}
def regular(path,root):
    path=Path(path);root=Path(root)
    need(root==root.resolve() and path.is_file() and not path.is_symlink()
         and path.resolve().is_relative_to(root),"Regular canonical owned file")
    for parent in path.parents:
        need(not parent.is_symlink(),"No source/input path symlink")
    st=path.stat();need(stat.S_ISREG(st.st_mode) and st.st_nlink==1,"Unaliased regular file")
def disk(path):
    rows=[]
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        left,right=line.split(" - ",1)
        mount=Path(left.split()[4].replace("\\040"," ").replace("\\134","\\"))
        if path==mount or mount in path.parents:rows.append((len(str(mount)),str(mount),right.split()[0]))
    need(bool(rows),"Known filesystem")
    _,mount,kind=max(rows)
    need(kind not in ("tmpfs","ramfs","proc","sysfs","devtmpfs"),"Disk-backed own work")
    for name in ("/tmp","/dev/shm","/run","/proc","/sys"):
        need(not path.is_relative_to(Path(name)),"Persistent work root")
    info=os.statvfs(path)
    return {"mount":mount,"type":kind,"available_bytes":info.f_bavail*info.f_frsize}
def verify(args):
    root=Path(args.root);inputs=Path(args.inputs)
    need(root.is_absolute() and root==root.resolve() and inputs.is_absolute()
         and inputs==inputs.resolve(),"Canonical absolute source/input roots")
    smpath=root/DIRECTORY/"SCIENCE_SOURCE_MANIFEST.json";regular(smpath,root)
    need(ident(smpath)["sha256"]==SCIENCE_MANIFEST_SHA,"Fixed scientific manifest")
    sm=strict(smpath.read_bytes())
    need(sm["driver_source_commit"]==SCIENCE_COMMIT and sm["shared_scientific_seconds"]==120,
         "Original driver and science clock")
    empath=root/DIRECTORY/"EXECUTION_SOURCE_MANIFEST.json";regular(empath,root)
    need(ident(empath)["sha256"]==args.execution_manifest_sha,"Fixed execution manifest")
    em=strict(empath.read_bytes())
    need(em["request_id"]==REQUEST and em["science_commit"]==SCIENCE_COMMIT
         and em["ordinary_input_pins"]==sm["inputs"],"Frozen execution/data binding")
    need(len(sm["sources"])==7 and sm["sources"][DIRECTORY+"/qualify.py"]["sha256"]==QUALIFIER_SHA,
         "Exactly seven original scientific sources")
    expected=set(sm["sources"])|{DIRECTORY+"/run_isolated.py",DIRECTORY+"/SCIENCE_SOURCE_MANIFEST.json"}
    need(set(em["files"])==expected,"Exact execution source namespace")
    actual=set()
    for path in root.rglob("*"):
        need(not path.is_symlink(),"No source symlink")
        if path.is_dir():continue
        regular(path,root);actual.add(path.relative_to(root).as_posix())
    need(actual==expected|{DIRECTORY+"/EXECUTION_SOURCE_MANIFEST.json"},"Exact source-file membership")
    sources={}
    for relative,pin in em["files"].items():
        rp=Path(relative)
        need(not rp.is_absolute() and ".." not in rp.parts,"Safe source path")
        regular(root/rp,root);sources[relative]=ident(root/rp)
        need(sources[relative]==pin,"Frozen source "+relative)
    for relative,pin in sm["sources"].items():
        need(sources[relative]==pin,"Original scientific source pin")
    observed={}
    for name,pin in sm["inputs"].items():
        need(Path(name).name==name,"Ordinary input name")
        path=inputs/name;regular(path,inputs);observed[name]=ident(path)
        need(observed[name]==pin,"Frozen ordinary input "+name)
    need(len(observed)==4 and sum(v["bytes"] for v in observed.values())==1790802,
         "Four ordinary inputs")
    return {"sources":sources,"inputs":observed,"science_manifest_sha256":SCIENCE_MANIFEST_SHA,
            "execution_manifest_sha256":args.execution_manifest_sha}
def set_parent_death(parent_pid):
    need(os.getppid()==parent_pid,"Parent before PDEATHSIG")
    need(_LIBC.prctl(1,signal.SIGKILL,0,0,0)==0,"PR_SET_PDEATHSIG")
    actual=ctypes.c_int(-1)
    need(_LIBC.prctl(2,ctypes.addressof(actual),0,0,0)==0
         and actual.value==signal.SIGKILL and os.getppid()==parent_pid,
         "PR_GET_PDEATHSIG and parent race")
    return actual.value
def worker(args):
    global _OWNED_WORK
    death=set_parent_death(args.parent_pid)
    resource.setrlimit(resource.RLIMIT_CPU,WORKER_CPU)
    resource.setrlimit(resource.RLIMIT_FSIZE,(FILE_MAX,FILE_MAX))
    work=Path(args.work);owner=strict((work/"OWNED_REQUEST.json").read_bytes())
    need(process_identity(args.parent_pid)==owner["parent"] and owner["request_id"]==REQUEST,
         "Exact parent/request identity")
    _OWNED_WORK=work
    before=verify(args)
    need(not any(name.startswith("tools.hcsn.") for name in sys.modules),"No scientific import before gate")
    state=resources()
    state.update(request_id=REQUEST,stage="awaiting_single_parent_gate",pdeathsig=death,
                 source_and_inputs=before,numeric_modules_loaded=False)
    need(sys.flags.isolated==1 and sys.dont_write_bytecode and state["rlimit_as"]==[WORKER_AS]*2
         and state["rlimit_cpu"]==list(WORKER_CPU) and state["identity"]["pgid"]==os.getpid(),
         "Actual child resource gate")
    write(work/"WORKER_READY.json",state)
    gate=os.read(args.gate_fd,1);os.close(args.gate_fd)
    need(gate==b"G" and os.getppid()==args.parent_pid,"Single parent admission byte")
    handshake=strict((work/"RESOURCE_HANDSHAKE.json").read_bytes())
    parent=process_identity(args.parent_pid)
    need(parent==owner["parent"] and handshake["worker"]["identity"]==state["identity"]
         and handshake["parent"]["identity"]==parent
         and handshake["parent"]["rlimit_as"]==[PARENT_AS]*2
         and handshake["total_owned_AS_bytes"]==PARENT_AS+WORKER_AS,"Actual parent/worker handshake")
    need(verify(args)==before,"Final pre-science source/data identity")
    root=Path(args.root);qualifier=root/DIRECTORY/"qualify.py"
    sys.argv=[str(qualifier),"--inputs",args.inputs,"--output",str(work/"science"),
        "--manifest",str(root/DIRECTORY/"SCIENCE_SOURCE_MANIFEST.json"),"--provider",args.provider]
    write(work/"SCIENCE_STARTED.json",{"request_id":REQUEST,"identity":state["identity"],
        "science_commit":SCIENCE_COMMIT,"monotonic":time.monotonic(),"resource_gate_verified":True})
    code=3;failures=[]
    try:
        runpy.run_path(str(qualifier),run_name="__main__");code=0
    except SystemExit as error:
        code=error.code if type(error.code) is int else 3
    except BaseException as error:
        failures.append({"stage":"qualifier","type":type(error).__name__,"message":str(error),
                         "traceback":traceback.format_exc()})
    finally:
        unchanged=False
        try:unchanged=verify(args)==before
        except BaseException as error:
            failures.append({"stage":"worker_postflight","type":type(error).__name__,"message":str(error)})
        if not unchanged:code=3
        write(work/"WORKER_TERMINAL.json",{"request_id":REQUEST,"identity":state["identity"],
            "exit_code":code,"source_and_input_unchanged":unchanged,"failures":failures,
            "resource":resources(),"pdeathsig_readback":death})
    return code
def exit_observation(child):
    found=os.waitid(os.P_PID,child.pid,os.WEXITED|os.WNOHANG|os.WNOWAIT)
    return None if found is None else {"code":found.si_code,"status":found.si_status}
def cleanup_owned(child,identity):
    result={"identity":identity,"signals":[],"errors":[],"reaped":False,
            "return_code":None,"group_absent_observed":None,"WNOWAIT_anchor":True}
    # No poll/wait before group signals: the unreaped leader pins its PID/PGID.
    for signum in (signal.SIGTERM,signal.SIGKILL):
        try:
            need(process_identity(child.pid)==identity and identity["pgid"]==child.pid,
                 "Unreaped owned group identity")
            os.killpg(child.pid,signum)
            result["signals"].append({"signal":int(signum),"sent":True})
        except ProcessLookupError:
            result["signals"].append({"signal":int(signum),"sent":False,"already_absent":True})
        except BaseException as error:
            result["errors"].append({"phase":"signal","type":type(error).__name__,"message":str(error)})
        if signum==signal.SIGTERM:
            until=min(time.monotonic()+2,_ORIGIN+220)
            try:
                while time.monotonic()<until and exit_observation(child) is None:time.sleep(.02)
            except BaseException as error:
                result["errors"].append({"phase":"term_observe","type":type(error).__name__,"message":str(error)})
    try:
        result["return_code"]=child.wait(timeout=max(.01,min(8,_ORIGIN+228-time.monotonic())))
        result["reaped"]=True
    except BaseException as error:
        result["errors"].append({"phase":"wait","type":type(error).__name__,"message":str(error)})
    if result["reaped"]:
        result["group_absent_observed"]=False
        for _ in range(20):
            try:os.killpg(child.pid,0)
            except ProcessLookupError:
                result["group_absent_observed"]=True;break
            except BaseException as error:
                result["errors"].append({"phase":"group_readonly_observe","type":type(error).__name__,"message":str(error)});break
            time.sleep(.01)
    return result
def inspect_science(work):
    path=work/"science"/"RESULTS.json";regular(path,work)
    need(path.stat().st_size<FILE_MAX,"Bounded scientific result")
    result=strict(path.read_bytes())
    review={"request_id":REQUEST,"execution_id":result.get("execution_id"),"result_identity":ident(path),
        "scope":"Saved bytes and counters only; zero additional model/ODE/queries","files":{},"checks":{}}
    valid=uuid.UUID(result["execution_id"])
    review["checks"]["uuid_request"]=(str(valid)==result["execution_id"] and valid.version==4
                                      and result["request_id"]==REQUEST)
    review["checks"]["thirteen_scientific_gates"]=(set(result.get("checks",{}))==set(EXPECTED_CHECKS)
        and all(v is True for v in result["checks"].values()))
    review["checks"]["source_input_manifest_unchanged"]=(result.get("source_before")==result.get("source_after")
        and result.get("input_before")==result.get("input_after")
        and result.get("manifest_identity")==result.get("manifest_after"))
    review["checks"]["runtime_not_adopted"]=result.get("runtime_adopted") is False
    rows=[row for case in result.get("editing",{}).get("cases",[])
          for fmt in case.get("formats",[]) for row in fmt.get("fields",[])]
    all_fields=len(rows)==18;total=0
    for row in rows:
        saved=row.get("write",{});name=saved.get("name","")
        if not name or name!=Path(name).name:all_fields=False;continue
        path=work/"science"/"parameters"/name
        if not path.is_file():all_fields=False;continue
        regular(path,work);body=path.read_bytes();observed=ident(path);total+=len(body)
        review["files"]["parameters/"+name]=observed
        all_fields=all_fields and (body.hex()==row.get("actual_bytes_hex")
            and observed=={"bytes":saved.get("bytes"),"sha256":saved.get("sha256")}
            and len(body) in (8,16) and row.get("global_qualified") is True
            and row.get("individual_pass") is True)
    review["checks"]["eighteen_actual_fields_216_bytes"]=(all_fields and len(review["files"])==18
        and total==216 and result.get("global_fields_qualified")==18)
    counts=result.get("budget",{}).get("counts",{})
    review["checks"]["four_solves_349_steps"]=(counts.get("solves")==4 and counts.get("steps")==349
        and counts.get("moment_table_reads")==4 and result.get("new_five_moment_solves")==4)
    identities=result.get("count_identities",{})
    review["checks"]["exact_count_identities"]=(bool(identities) and all(v is True for v in identities.values())
        and result.get("core_product_slots")==3708474 and result.get("extra_algebra_product_slots")==27060)
    review["checks"]["original_120_seconds"]=0<=result.get("scientific_seconds_through_final_checks",float("inf"))<=120
    review["checks"]["no_new_raw_finance_or_paths"]=(result.get("new_raw_HX_evaluations")==0
        and result.get("new_stochastic_paths")==0)
    review["accepted"]=(result.get("status")=="completed" and result.get("accepted") is True
        and not result.get("failures") and all(review["checks"].values()))
    write(work/"SAVED_TERMINAL_REVIEW.json",review)
    return review
def initialize_artifacts(directory):
    directory=Path(directory)
    need(directory.is_dir() and directory==directory.resolve(),"Canonical existing artifact root")
    names=["R15F_ARTIFACT_%02d.zip"%i for i in range(ARCHIVE_PARTS)]+["R15F_RECEIPT.json"]
    need(all(not (directory/name).exists() for name in names),"Existing request artifacts: recover instead of replay")
    for i in range(ARCHIVE_PARTS):
        with zipfile.ZipFile(directory/("R15F_ARTIFACT_%02d.zip"%i),"x",compression=zipfile.ZIP_STORED,allowZip64=False):pass
    return directory
def archive_all(root,work,artifacts):
    paths=[];total=0
    for prefix,base in (("source",root),("run",work)):
        for path in sorted(base.rglob("*")):
            need(not path.is_symlink(),"No artifact symlink")
            if path.is_dir():continue
            regular(path,base);pin=ident(path);total+=pin["bytes"]
            need(pin["bytes"]<FILE_MAX and total<=RAW_MAX and len(paths)<160,"Complete raw artifact cap")
            paths.append((path,prefix+"/"+path.relative_to(base).as_posix(),pin))
    for path in sorted(root.parent.glob("BOOTSTRAP_*.json")):
        regular(path,root.parent);pin=ident(path);total+=pin["bytes"]
        need(pin["bytes"]<FILE_MAX and total<=RAW_MAX and len(paths)<160,"Bootstrap raw cap")
        paths.append((path,"bootstrap/"+path.name,pin))
    membership=[];part=0;archive=None
    try:
        for path,name,pin in paths:
            cost=pin["bytes"]+2*len(name.encode())+128
            need(cost+22<=FILE_MAX,"Full raw file must fit one bounded ZIP")
            while True:
                need(part<ARCHIVE_PARTS,"Fixed ZIP part count")
                output=artifacts/("R15F_ARTIFACT_%02d.zip"%part)
                if archive is None:archive=zipfile.ZipFile(output,"a",compression=zipfile.ZIP_STORED,allowZip64=False)
                archive.fp.flush()
                central=22+sum(46+len(x.filename.encode())+len(x.extra)+len(x.comment) for x in archive.filelist)
                if archive.fp.tell()+central+cost<=FILE_MAX:break
                archive.close();archive=None;part+=1
            info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.create_system=3
            info.external_attr=(stat.S_IFREG|0o600)<<16
            body=path.read_bytes()
            need({"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest()}==pin,"Stable raw bytes during ZIP")
            archive.writestr(info,body);membership.append({"part":part,"name":name,**pin})
    finally:
        if archive is not None:archive.close()
    parts=[]
    for i in range(ARCHIVE_PARTS):
        output=artifacts/("R15F_ARTIFACT_%02d.zip"%i);pin=ident(output)
        need(pin["bytes"]<=FILE_MAX,"Actual ZIP part cap")
        expected=[row for row in membership if row["part"]==i]
        with zipfile.ZipFile(output,"r") as check:
            need([x.filename for x in check.infolist()]==[x["name"] for x in expected],"ZIP member namespace")
            for row in expected:
                h=hashlib.sha256();count=0
                with check.open(row["name"],"r") as stream:
                    for body in iter(lambda:stream.read(65536),b""):
                        count+=len(body);h.update(body)
                need(count==row["bytes"] and h.hexdigest()==row["sha256"],"Every ZIP member byte readback")
        parts.append({"name":output.name,**pin})
    need(sum(x["bytes"] for x in parts)<=ARCHIVE_MAX,"All archives total cap")
    return {"parts":parts,"raw_files":membership,"raw_total_bytes":total,
            "all_raw_members_readback":True,"compression":"ZIP_STORED"}
def run_parent(args):
    global _OWNED_WORK
    work=Path(args.work);root=Path(args.root)
    need(work.is_absolute() and work==work.resolve() and not work.exists()
         and not work.is_relative_to(root) and not root.is_relative_to(work),"Fresh separate own work root")
    work.mkdir(parents=True,mode=0o700);_OWNED_WORK=work
    state={"schema":"hepta.hcsn.r15.financial-owned-wrapper.v1","request_id":REQUEST,
        "execution_id":str(uuid.uuid4()),"provider":args.provider,"science_commit":SCIENCE_COMMIT,
        "status":"started","science_accepted":False,"failures":[],"worker_creation_attempted":False,
        "worker_creation_returned":False,"worker_creation_unknown":False,"owned_worker_reaped":None,
        "execution_gate_attempted":False,"execution_gate_sent":False,"new_scientific_attempts":0,
        "total_owned_AS_bytes":PARENT_AS+WORKER_AS,"scope":"Two owned processes; no whole-provider aggregate claim"}
    child=None;child_id=None;parent=None;fds={};handles=[];popen_entered=False
    artifacts=None;before=None
    def checkpoint():write(work/"WRAPPER_STATUS.json",state)
    def failure(phase,error):
        state["failures"].append({"phase":phase,"type":type(error).__name__,"message":str(error)})
    checkpoint()
    try:
        resource.setrlimit(resource.RLIMIT_CPU,(PARENT_CPU[0],resource.getrlimit(resource.RLIMIT_CPU)[1]))
        resource.setrlimit(resource.RLIMIT_FSIZE,(FILE_MAX,FILE_MAX))
        parent=process_identity(os.getpid());state["parent_pre_spawn"]=resources()
        need(state["parent_pre_spawn"]["memory"]["VmSize_bytes"]<=PARENT_AS,"Actual parent AS admission")
        state["filesystem"]=disk(work)
        need(state["filesystem"]["available_bytes"]>=96*_MIB,"96 MiB writable disk before worker")
        artifacts=initialize_artifacts(args.artifacts)
        write(artifacts/"R15F_RECEIPT.json",{"request_id":REQUEST,"status":"started","science_accepted":False})
        before=verify(args);state["source_input_before"]=before
        write(work/"OWNED_REQUEST.json",{"request_id":REQUEST,"parent":parent,
            "wrapper_execution_id":state["execution_id"],"execution_manifest_sha256":args.execution_manifest_sha})
        fds["read"],fds["write"]=os.pipe()
        argv=[sys.executable,"-I","-B",str(Path(__file__).resolve()),"--worker",
            "--root",str(root),"--inputs",args.inputs,"--work",str(work),"--artifacts",args.artifacts,
            "--provider",args.provider,"--execution-manifest-sha",args.execution_manifest_sha,
            "--parent-pid",str(os.getpid()),"--gate-fd",str(fds["read"])]
        state["worker_argv"]=argv
        stdout=(work/"WORKER_STDOUT.txt").open("xb");handles.append(stdout)
        stderr=(work/"WORKER_STDERR.txt").open("xb");handles.append(stderr)
        state.update(worker_creation_attempted=True,worker_creation_unknown=True,
                     spawn_monotonic=time.monotonic(),worker_starts=None)
        checkpoint();popen_entered=True
        child=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
            pass_fds=(fds["read"],),start_new_session=True,preexec_fn=lambda:set_parent_death(parent["pid"]))
        state.update(worker_creation_returned=True,worker_creation_unknown=False,worker_starts=1,worker_pid=child.pid)
        checkpoint()
        child_id=owned_identity(child,parent);state["worker_identity"]=child_id
        os.close(fds.pop("read"))
        resource.setrlimit(resource.RLIMIT_AS,(PARENT_AS,PARENT_AS))
        resource.setrlimit(resource.RLIMIT_CPU,PARENT_CPU)
        ready_deadline=min(state["spawn_monotonic"]+READY_SECONDS,_ORIGIN+WORKER_CUTOFF)
        while not (work/"WORKER_READY.json").exists():
            observed=exit_observation(child)
            need(observed is None,"Worker exited before readiness: "+str(observed))
            need(time.monotonic()<ready_deadline,"Worker readiness deadline");time.sleep(.025)
        ready=strict((work/"WORKER_READY.json").read_bytes())
        need(ready["identity"]==child_id and ready["source_and_inputs"]==before
             and ready["rlimit_as"]==[WORKER_AS]*2 and ready["rlimit_cpu"]==list(WORKER_CPU)
             and ready["pdeathsig"]==signal.SIGKILL,"Owned worker readiness match")
        parent_state=resources()
        need(parent_state["rlimit_as"]==[PARENT_AS]*2 and parent_state["rlimit_cpu"]==list(PARENT_CPU),
             "Hardened parent before science")
        write(work/"RESOURCE_HANDSHAKE.json",{"request_id":REQUEST,"parent":parent_state,"worker":ready,
            "total_owned_AS_bytes":PARENT_AS+WORKER_AS,"whole_provider_aggregate_claimed":False})
        state["ready_monotonic"]=time.monotonic();state["execution_gate_attempted"]=True
        state["new_scientific_attempts"]=None;checkpoint()
        need(os.write(fds["write"],b"G")==1,"Single gate write")
        state["execution_gate_sent"]=True;state["new_scientific_attempts"]=1
        os.close(fds.pop("write"));checkpoint()
        deadline=min(state["spawn_monotonic"]+WORKER_SECONDS,_ORIGIN+WORKER_CUTOFF)
        state["worker_deadline_monotonic"]=deadline;checkpoint()
        while True:
            observed=exit_observation(child)
            if observed is not None:
                state["exit_observed_without_reap"]=observed;break
            need(time.monotonic()<deadline,"Owned worker wall deadline");time.sleep(.05)
        state["worker_observation_finished_monotonic"]=time.monotonic()
    except BaseException as error:
        failure("owned_execution",error);state["execution_traceback"]=traceback.format_exc()
    finally:
        for name,fd in list(fds.items()):
            try:os.close(fd)
            except BaseException as error:failure("close_gate_"+name,error)
        try:
            if child is not None:
                if child_id is None:child_id=owned_identity(child,parent);state["worker_identity"]=child_id
                cleanup=cleanup_owned(child,child_id);state["cleanup"]=cleanup
                state["owned_worker_reaped"]=cleanup["reaped"];state["worker_return_code"]=cleanup["return_code"]
                state["owned_group_absent"]=cleanup["group_absent_observed"]
                if cleanup["errors"]:state["failures"].extend({"phase":"cleanup",**e} for e in cleanup["errors"])
            else:
                state["owned_worker_reaped"]=None if popen_entered else True
                state["worker_creation_unknown"]=popen_entered and not state["worker_creation_returned"]
                if not popen_entered:state["worker_starts"]=0
        except BaseException as error:
            state["owned_worker_reaped"]=None;failure("cleanup",error)
        for handle in handles:
            try:handle.flush();os.fsync(handle.fileno())
            except BaseException as error:failure("flush_worker_stream",error)
            try:handle.close()
            except BaseException as error:failure("close_worker_stream",error)
        try:
            after=verify(args);state["source_input_after"]=after
            state["source_input_unchanged"]=before is not None and before==after
        except BaseException as error:state["source_input_unchanged"]=False;failure("parent_postflight",error)
        terminal=None;review=None
        try:
            path=work/"WORKER_TERMINAL.json"
            if path.exists():regular(path,work);terminal=strict(path.read_bytes())
            state["worker_terminal"]=terminal
            marker_path=work/"SCIENCE_STARTED.json";state["scientific_execution_confirmed"]=marker_path.exists()
            if marker_path.exists():
                regular(marker_path,work);marker=strict(marker_path.read_bytes())
                need(marker["identity"]==child_id and marker["resource_gate_verified"] is True,"Science marker identity")
            review=inspect_science(work);state["saved_terminal_review"]=review
        except BaseException as error:failure("saved_terminal_review",error)
        terminal_ok=(terminal is not None and terminal.get("identity")==child_id and terminal.get("exit_code")==0
            and terminal.get("source_and_input_unchanged") is True and not terminal.get("failures"))
        state["science_accepted"]=(not state["failures"] and state["source_input_unchanged"]
            and state["owned_worker_reaped"] is True and state.get("owned_group_absent") is True
            and state.get("worker_return_code")==0 and state["execution_gate_sent"] and terminal_ok
            and review is not None and review["accepted"] is True)
        state["status"]="computed_before_archive" if state["science_accepted"] else "failed"
        state["entry_elapsed_before_archive"]=time.monotonic()-_ORIGIN;state["popen_call_entered"]=popen_entered
        try:state["parent_terminal_resource"]=resources()
        except BaseException as error:
            state["parent_terminal_resource"]={"unavailable":str(error)};failure("terminal_resource",error)
            state["science_accepted"]=False
        try:checkpoint()
        except BaseException as error:failure("terminal_checkpoint",error);state["science_accepted"]=False
    archive=None
    try:
        need(artifacts is not None,"Artifact slots admitted")
        archive=archive_all(root,work,artifacts)
        need(time.monotonic()-_ORIGIN<OUTER_SECONDS,"Archive and member checks inside original outer clock")
    except BaseException as error:
        state["science_accepted"]=False;failure("archive",error)
        try:checkpoint()
        except BaseException as checkpoint_error:failure("archive_failure_checkpoint",checkpoint_error)
    receipt={"schema":"hepta.hcsn.r15.financial-final-receipt.v1","request_id":REQUEST,
        "wrapper_execution_id":state["execution_id"],"provider":args.provider,"source_commit":SCIENCE_COMMIT,
        "science_accepted":state["science_accepted"],"status":"completed" if state["science_accepted"] else "failed",
        "worker_creation_attempted":state["worker_creation_attempted"],"popen_call_entered":popen_entered,
        "worker_creation_returned":state["worker_creation_returned"],"worker_creation_unknown":state["worker_creation_unknown"],
        "worker_starts":state.get("worker_starts"),"new_scientific_attempts":state["new_scientific_attempts"],
        "owned_worker_reaped":state["owned_worker_reaped"],"owned_group_absent":state.get("owned_group_absent"),
        "scientific_execution_confirmed":state.get("scientific_execution_confirmed",False),
        "execution_gate_sent":state["execution_gate_sent"],"worker_return_code":state.get("worker_return_code"),
        "actual_resource":state["parent_terminal_resource"],"total_owned_AS_bytes":PARENT_AS+WORKER_AS,
        "archives":archive,"failures":state["failures"],"entry_elapsed_before_final_receipt":time.monotonic()-_ORIGIN,
        "source_input_unchanged":state["source_input_unchanged"],"wrapper_status_identity":ident(work/"WRAPPER_STATUS.json"),
        "field_admission_requires_exit0_and_post_zip_collection":True}
    need(len(json.dumps(receipt,sort_keys=True,separators=(",",":"),allow_nan=False).encode())+1<=256*1024,
         "Final receipt metadata cap")
    path=Path(args.artifacts)/"R15F_RECEIPT.json";write(path,receipt)
    elapsed=time.monotonic()-_ORIGIN
    accepted=receipt["science_accepted"] and elapsed<OUTER_SECONDS
    print(json.dumps({"schema":"hepta.hcsn.r15.financial-post-zip-collection.v1","request_id":REQUEST,
        "accepted":accepted,"wrapper_execution_id":state["execution_id"],"receipt_identity":ident(path),
        "entry_elapsed_after_final_receipt":elapsed,"all_archive_members_readback":archive is not None,
        "post_zip_stdout_not_inside_archives":True,"owned_worker_reaped":state["owned_worker_reaped"]},
        sort_keys=True),flush=True)
    return 0 if accepted else 2
def main():
    sys.set_int_max_str_digits(200000)
    parser=argparse.ArgumentParser()
    for name in ("root","inputs","work","artifacts","provider","execution-manifest-sha"):
        parser.add_argument("--"+name,required=True)
    parser.add_argument("--worker",action="store_true")
    parser.add_argument("--parent-pid",type=int);parser.add_argument("--gate-fd",type=int)
    args=parser.parse_args()
    try:return worker(args) if args.worker else run_parent(args)
    except BaseException as error:
        body={"request_id":REQUEST,"science_accepted":False,"status":"outer_failure","worker":args.worker,
              "type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc(),
              "entry_elapsed":time.monotonic()-_ORIGIN,"creation_and_cleanup_must_not_be_inferred_from_this_failure":True}
        try:
            target=Path(args.work)
            if _OWNED_WORK is not None and target==_OWNED_WORK and target.is_dir():write(target/"OUTER_FAILURE.json",body)
        except BaseException:pass
        print(json.dumps(body,sort_keys=True),flush=True);return 3
if __name__=="__main__":raise SystemExit(main())
