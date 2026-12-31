"""Owned R14 scientific child, ordinary inputs, bounded raw output archives."""
import os,sys,time,signal,resource
_ENTRY=time.monotonic()
_ORIGIN=float(os.environ.get("HCSN_R14_ENTRY_MONOTONIC",str(_ENTRY)))
_IS_WORKER="--worker" in sys.argv
_REMAINING=420-(time.monotonic()-_ORIGIN)
if not 0<_REMAINING<=420:raise RuntimeError("Invalid or expired entry deadline")
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM})
signal.setitimer(signal.ITIMER_REAL,min(_REMAINING,360 if _IS_WORKER else 420))
_MIB=1<<20
_SOFT=768*_MIB if _IS_WORKER else 256*_MIB
_OLD_AS=resource.getrlimit(resource.RLIMIT_AS)
if _OLD_AS[1]!=resource.RLIM_INFINITY and _OLD_AS[1]<768*_MIB:
    raise RuntimeError("Inherited AS hard limit cannot admit registered child")
resource.setrlimit(resource.RLIMIT_AS,(_SOFT,_SOFT if _IS_WORKER else _OLD_AS[1]))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
_ALLOWED=os.sched_getaffinity(0)
_CPU=int(os.environ.get("HCSN_R14_CPU",str(min(_ALLOWED))))
if _CPU not in _ALLOWED:raise RuntimeError("Requested CPU outside inherited affinity")
os.sched_setaffinity(0,{_CPU})
os.environ["HCSN_R14_CPU"]=str(_CPU)
os.environ["HCSN_R14_ENTRY_MONOTONIC"]=repr(_ORIGIN)
for _key in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[_key]="1"
os.environ["PYTHONDONTWRITEBYTECODE"]="1"
import argparse,ctypes,hashlib,json,runpy,stat,subprocess,traceback,uuid,zipfile
from pathlib import Path
REQUEST="hcsn-r14-parameter-field-20261231-v1"
SCIENCE_COMMIT="28e6a28054dbdcdb446c5d527f0d41247f6f9549"
DIRECTORY="tools/hcsn/parameter_taylor_field_20261231_r14"
SCIENCE_MANIFEST_SHA="c4d10f4cc6e05eb609cb0d80ffdd3ba49b636cf58f1885f275f33edc632415ef"
PARENT_AS=256*_MIB
WORKER_AS=768*_MIB
FILE_MAX=3*_MIB
RAW_MAX=31*_MIB
ARCHIVE_MAX=31*_MIB
ARCHIVE_PARTS=12
READY_SECONDS=30
WORKER_SECONDS=360
PARENT_CPU=(60,65)
WORKER_CPU=(330,335)
EXPECTED_CHECKS=("source_and_resource_preflight","four_fixed_input_identities",
"two_integer_fraction_polynomial_controls","eight_initial_rejections_without_science",
"three_constant_closed_coefficient_controls","duplicate_solve_rejection_without_science",
"financial_full_residual_coefficient_field","saved_R11_coefficient_compatibility",
"five_fixed_inverses_and_thirty_actual_fields","exact_registered_operation_counts",
"full_journal_and_output_budget","source_and_input_postflight","scientific_300_seconds")
_OWNED_WORK=None
def need(value,message):
    if not value:raise RuntimeError(message)
def ident(path):
    h=hashlib.sha256();size=0
    with Path(path).open("rb") as stream:
        for body in iter(lambda:stream.read(65536),b""):
            size+=len(body);h.update(body)
    return {"bytes":size,"sha256":h.hexdigest()}
def strict(raw):
    def pairs(items):
        out={}
        for k,v in items:
            need(k not in out,"Duplicate JSON key");out[k]=v
        return out
    def bad(v):raise ValueError("Nonfinite JSON "+v)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)
def write(path,value):
    path=Path(path);temporary=path.with_name(path.name+".pending")
    body=(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    need(len(body)<FILE_MAX,"Wrapper record cap")
    with temporary.open("xb") as stream:
        need(stream.write(body)==len(body),"Full wrapper write")
        stream.flush();os.fsync(stream.fileno())
    os.replace(temporary,path)
def process_identity(pid):
    values=Path("/proc/"+str(pid)+"/stat").read_text().rsplit(")",1)[1].split()
    return {"pid":int(pid),"ppid":int(values[1]),"pgid":os.getpgid(pid),"start_ticks":int(values[19])}
def owned_identity(child,parent):
    need(process_identity(os.getpid())==parent,"Owning parent identity changed")
    found=process_identity(child.pid)
    need(found["ppid"]==parent["pid"] and found["pgid"]==child.pid,"Direct session-leader child required")
    return found
def memory():
    result={}
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith(("VmSize:","VmRSS:","VmPeak:")):
            key,value=line.split(":",1);result[key+"_bytes"]=int(value.split()[0])*1024
    result["max_rss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    return result
def threads():
    rows={}
    for item in Path("/proc/self/task").iterdir():
        try:
            os.sched_setaffinity(int(item.name),{_CPU})
            rows[item.name]=sorted(os.sched_getaffinity(int(item.name)))
        except ProcessLookupError:pass
    need(rows and all(v==[_CPU] for v in rows.values()),"Owned threads share fixed CPU")
    return rows
def regular(path,root):
    path=Path(path);root=Path(root).resolve()
    need(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root),"Regular owned file")
    for parent in path.parents:
        if parent==root:break
        need(not parent.is_symlink(),"No symlink in owned path")
    st=path.stat();need(stat.S_ISREG(st.st_mode) and st.st_nlink==1,"Single regular file")
def resources():
    return {"identity":process_identity(os.getpid()),"thread_affinities":threads(),
        "rlimit_as":list(resource.getrlimit(resource.RLIMIT_AS)),
        "rlimit_cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),
        "rlimit_fsize":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
        "memory":memory(),"entry_elapsed":time.monotonic()-_ORIGIN}
def verify(args):
    root=Path(args.root).resolve();inputs=Path(args.inputs).resolve()
    manifest_path=root/DIRECTORY/"SCIENCE_SOURCE_MANIFEST.json"
    regular(manifest_path,root)
    need(ident(manifest_path)["sha256"]==SCIENCE_MANIFEST_SHA,"Exact science manifest")
    sm=strict(manifest_path.read_bytes())
    execution_path=root/DIRECTORY/"EXECUTION_SOURCE_MANIFEST.json"
    regular(execution_path,root)
    need(ident(execution_path)["sha256"]==args.execution_manifest_sha,"Exact execution manifest")
    em=strict(execution_path.read_bytes())
    need(em["request_id"]==REQUEST and em["science_commit"]==SCIENCE_COMMIT,"Frozen request/source identity")
    sources={}
    for relative,pin in em["files"].items():
        rp=Path(relative)
        need(not rp.is_absolute() and ".." not in rp.parts,"Safe source relative path")
        path=root/rp;regular(path,root);sources[relative]=ident(path)
        need(sources[relative]==pin,"Exact source pin "+relative)
    need(set(sm["sources"])==set(name for name in (
        "error_kernels.py","jet_core.py","multi_target_edit.py","algebra_controls.py","qualify.py")),
        "Exact scientific source namespace")
    for name,pin in sm["sources"].items():
        need(sources.get(DIRECTORY+"/"+name)==pin,"Scientific source in execution manifest")
    need(DIRECTORY+"/run_isolated.py" in sources,"Wrapper bound by source manifest")
    observed={}
    for name,pin in sm["inputs"].items():
        need(Path(name).name==name,"Ordinary input name")
        path=inputs/name;regular(path,inputs);observed[name]=ident(path)
        need(observed[name]==pin,"Exact data pin "+name)
    return {"sources":sources,"inputs":observed,"science_manifest_sha256":SCIENCE_MANIFEST_SHA,
            "execution_manifest_sha256":args.execution_manifest_sha}

def worker(args):
    global _OWNED_WORK
    resource.setrlimit(resource.RLIMIT_CPU,WORKER_CPU)
    resource.setrlimit(resource.RLIMIT_FSIZE,(FILE_MAX,FILE_MAX))
    work=Path(args.work).resolve()
    owner=strict((work/"OWNED_REQUEST.json").read_bytes())
    signal.signal(signal.SIGTERM,signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGTERM})
    actual_mask=signal.pthread_sigmask(signal.SIG_BLOCK,set())
    need(signal.SIGTERM not in actual_mask,"SIGTERM must be actually unblocked")
    libc=ctypes.CDLL(None,use_errno=True)
    libc.prctl.argtypes=(ctypes.c_int,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong)
    libc.prctl.restype=ctypes.c_int
    need(libc.prctl(1,signal.SIGTERM,0,0,0)==0,"PR_SET_PDEATHSIG")
    death=ctypes.c_int(-1)
    need(libc.prctl(2,ctypes.addressof(death),0,0,0)==0 and death.value==signal.SIGTERM,"PR_GET_PDEATHSIG")
    need(os.getppid()==args.parent_pid and process_identity(args.parent_pid)==owner["parent"],
         "Owning parent race check")
    need(owner["request_id"]==REQUEST,"Worker request identity")
    _OWNED_WORK=work
    before=verify(args)
    need(not any(name.startswith("tools.hcsn.") for name in sys.modules),"Scientific import before gate")
    state=resources()
    state.update(request_id=REQUEST,stage="awaiting_one_parent_gate",pdeathsig=death.value,
                 source_and_inputs=before,numeric_modules_loaded=False,
                 blocked_signal_numbers=sorted(int(s) for s in signal.pthread_sigmask(signal.SIG_BLOCK,set())),
                 sigterm_handler_is_default=signal.getsignal(signal.SIGTERM)==signal.SIG_DFL)
    need(state["rlimit_as"]==[WORKER_AS,WORKER_AS]
        and state["rlimit_cpu"]==list(WORKER_CPU)
        and state["identity"]["pgid"]==os.getpid(),"Actual child resource gate")
    write(work/"WORKER_READY.json",state)
    gate=os.read(args.gate_fd,1);os.close(args.gate_fd)
    need(gate==b"G" and os.getppid()==args.parent_pid,"Owning parent one-byte admission")
    handshake=strict((work/"RESOURCE_HANDSHAKE.json").read_bytes())
    parent=process_identity(args.parent_pid)
    need(parent==owner["parent"] and handshake["worker"]["identity"]==state["identity"]
        and handshake["parent"]["identity"]==parent
        and handshake["parent"]["rlimit_as"]==[PARENT_AS,PARENT_AS]
        and handshake["total_owned_AS_bytes"]==PARENT_AS+WORKER_AS,
        "Final parent/child resource handshake")
    need(verify(args)==before,"Final pre-science identity")
    root=Path(args.root).resolve()
    qualifier=root/DIRECTORY/"qualify.py"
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
            "resource":resources(),"pdeathsig_readback":death.value})
    return code

def terminate_owned(child,identity):
    events=[]
    if child is None:return events
    if child.poll() is not None:
        child.wait();return events
    for sig,grace in ((signal.SIGTERM,2),(signal.SIGKILL,8)):
        if child.poll() is not None:
            child.wait();break
        try:current=process_identity(child.pid)
        except (ProcessLookupError,FileNotFoundError):
            child.wait(timeout=grace);break
        if current!=identity or current["pgid"]!=child.pid:
            events.append({"signal":sig.name,"sent":False,"reason":"identity_mismatch"})
            break
        try:os.killpg(child.pid,sig)
        except ProcessLookupError:
            events.append({"signal":sig.name,"sent":False,"reason":"group_already_exited"})
            child.wait(timeout=grace);break
        events.append({"signal":sig.name,"sent":True,"identity":identity})
        try:child.wait(timeout=grace)
        except subprocess.TimeoutExpired:continue
    return events

def inspect_science(work):
    path=work/"science"/"RESULTS.json"
    regular(path,work);need(path.stat().st_size<FILE_MAX,"Result size")
    result=strict(path.read_bytes())
    receipt={"request_id":REQUEST,"execution_id":result.get("execution_id"),
        "result_identity":ident(path),"science_accepted":result.get("accepted") is True,
        "scope":"Stored bytes and terminal flags only; zero new model/ODE/queries",
        "files":{},"checks":{}}
    valid=uuid.UUID(result["execution_id"])
    receipt["checks"]["uuid_request"]=str(valid)==result["execution_id"] and valid.version==4 and result["request_id"]==REQUEST
    receipt["checks"]["thirteen_gates"]=(set(result.get("checks",{}))==set(EXPECTED_CHECKS)
        and all(v is True for v in result["checks"].values()))
    receipt["checks"]["source_inputs_unchanged"]=(result.get("source_before")==result.get("source_after")
        and result.get("input_before")==result.get("input_after"))
    receipt["checks"]["runtime_not_adopted"]=result.get("runtime_adopted") is False
    rows=[r for case in result.get("editing",{}).get("cases",[])
          for fmt in case.get("formats",[]) for r in fmt.get("fields",[])]
    all_fields=len(rows)==30
    for row in rows:
        saved=row.get("write",{})
        name=saved.get("name","")
        if name!=Path(name).name:all_fields=False;continue
        p=work/"science"/"parameters"/name
        if not p.is_file():all_fields=False;continue
        regular(p,work)
        body=p.read_bytes();observed=ident(p)
        receipt["files"]["parameters/"+name]=observed
        good=(body.hex()==row.get("actual_bytes_hex") and observed["sha256"]==saved.get("sha256")
            and observed["bytes"]==saved.get("bytes") in (8,16)
            and row.get("global_qualified") is True and row.get("individual_pass") is True)
        all_fields=all_fields and good
    receipt["checks"]["thirty_real_fields"]=all_fields and result.get("global_fields_qualified")==30
    c=result.get("budget",{}).get("counts",{})
    receipt["checks"]["four_solves_349_steps"]=c.get("solves")==4 and c.get("steps")==349
    receipt["checks"]["science_time"]=0<=result.get("scientific_seconds_through_final_checks",float("inf"))<=300
    receipt["accepted"]=(result.get("status")=="completed" and result.get("accepted") is True
        and not result.get("failures") and all(receipt["checks"].values()))
    write(work/"SAVED_TERMINAL_REVIEW.json",receipt)
    return receipt

def initialize_artifacts(directory):
    directory=Path(directory).resolve()
    need(directory.is_dir(),"Artifact directory must exist")
    names=["R14_ARTIFACT_%02d.zip"%i for i in range(ARCHIVE_PARTS)]+["R14_RECEIPT.json"]
    need(all(not (directory/name).exists() for name in names),"Existing artifact identity; recover instead of replay")
    for i in range(ARCHIVE_PARTS):
        path=directory/("R14_ARTIFACT_%02d.zip"%i)
        with zipfile.ZipFile(path,"x",compression=zipfile.ZIP_STORED,allowZip64=False):pass
    return directory
def archive_all(root,work,artifacts):
    paths=[];total=0
    for prefix,base in (("source",root),("run",work)):
        for path in sorted(base.rglob("*")):
            need(not path.is_symlink(),"No artifact symlink")
            if path.is_dir():continue
            regular(path,base)
            size=path.stat().st_size;total+=size
            need(size<FILE_MAX and total<=RAW_MAX and len(paths)<160,"Complete raw artifact budget")
            paths.append((path,prefix+"/"+path.relative_to(base).as_posix(),ident(path)))
    for path in sorted(root.parent.glob("BOOTSTRAP_*.json")):
        regular(path,root.parent);pin=ident(path);total+=pin["bytes"]
        need(pin["bytes"]<FILE_MAX and total<=RAW_MAX,"Bootstrap record artifact cap")
        paths.append((path,"bootstrap/"+path.name,pin))
    membership=[];part=0;archive=None
    try:
        for path,name,pin in paths:
            cost=pin["bytes"]+2*len(name.encode())+128
            need(cost+22<=FILE_MAX,"Raw file cannot fit a bounded archive")
            while True:
                need(part<ARCHIVE_PARTS,"Bounded artifact part count")
                output=artifacts/("R14_ARTIFACT_%02d.zip"%part)
                if archive is None:
                    archive=zipfile.ZipFile(output,"a",compression=zipfile.ZIP_STORED,allowZip64=False)
                archive.fp.flush()
                directory_bytes=22+sum(46+len(i.filename.encode())+len(i.extra)+len(i.comment)
                                       for i in archive.filelist)
                if archive.fp.tell()+directory_bytes+cost<=FILE_MAX:break
                archive.close();archive=None;part+=1
            info=zipfile.ZipInfo(name,(1980,1,1,0,0,0))
            info.create_system=3;info.external_attr=(stat.S_IFREG|0o600)<<16
            body=path.read_bytes()
            need({"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest()}==pin,"Raw source changed while archiving")
            archive.writestr(info,body)
            membership.append({"part":part,"name":name,**pin})
    finally:
        if archive is not None:archive.close()
    actual=[]
    for i in range(ARCHIVE_PARTS):
        output=artifacts/("R14_ARTIFACT_%02d.zip"%i)
        pin=ident(output);need(pin["bytes"]<=FILE_MAX,"Actual ZIP part cap")
        with zipfile.ZipFile(output,"r") as check:
            listed=check.infolist()
            expected=[row for row in membership if row["part"]==i]
            need([row.filename for row in listed]==[row["name"] for row in expected],"ZIP namespace readback")
            for observed,row in zip(listed,expected):
                digest=hashlib.sha256();count=0
                with check.open(observed,"r") as stream:
                    for chunk in iter(lambda:stream.read(65536),b""):
                        count+=len(chunk);digest.update(chunk)
                need(count==row["bytes"] and digest.hexdigest()==row["sha256"],"ZIP full-byte readback")
        actual.append({"name":output.name,**pin})
    need(sum(row["bytes"] for row in actual)<=ARCHIVE_MAX,"All output archives total")
    return {"parts":actual,"raw_files":membership,"raw_total_bytes":total,
            "all_raw_members_readback":True,"compression":"ZIP_STORED"}

def run_parent(args):
    global _OWNED_WORK
    work=Path(args.work).resolve();root=Path(args.root).resolve()
    need(not work.exists() and not work.is_relative_to(root) and not root.is_relative_to(work),
         "Fresh separate run and source directories")
    work.mkdir(parents=True,mode=0o700)
    _OWNED_WORK=work
    state={"schema":"hepta.hcsn.r14.owned-wrapper.v1","request_id":REQUEST,
        "execution_id":str(uuid.uuid4()),"provider":args.provider,"science_commit":SCIENCE_COMMIT,
        "status":"started","science_accepted":False,"failures":[],
        "worker_creation_attempted":False,"worker_creation_returned":False,
        "worker_creation_unknown":False,"owned_worker_reaped":False,"execution_gate_sent":False,
        "cleanup":[],"new_scientific_attempts":0,"total_owned_AS_bytes":PARENT_AS+WORKER_AS}
    child=None;child_id=None;gate_read=None;gate_write=None;handles=[];spawn_call_entered=False
    artifacts=None;before=None;parent=None
    def checkpoint():write(work/"WRAPPER_STATUS.json",state)
    checkpoint()
    try:
        resource.setrlimit(resource.RLIMIT_CPU,(PARENT_CPU[0],resource.getrlimit(resource.RLIMIT_CPU)[1]))
        resource.setrlimit(resource.RLIMIT_FSIZE,(FILE_MAX,FILE_MAX))
        parent=process_identity(os.getpid())
        state["parent_pre_spawn"]=resources()
        need(state["parent_pre_spawn"]["memory"]["VmSize_bytes"]<=PARENT_AS,"Actual parent AS admission")
        artifacts=initialize_artifacts(args.artifacts)
        write(artifacts/"R14_RECEIPT.json",{"request_id":REQUEST,"status":"started","science_accepted":False,
            "wrapper_execution_id":state["execution_id"]})
        before=verify(args);state["source_input_before"]=before
        need(os.statvfs(work).f_bavail*os.statvfs(work).f_frsize>=96*_MIB,
             "At least 96 MiB writable space before scientific child")
        write(work/"OWNED_REQUEST.json",{"request_id":REQUEST,"parent":parent,
            "wrapper_execution_id":state["execution_id"],"execution_manifest_sha256":args.execution_manifest_sha})
        gate_read,gate_write=os.pipe()
        argv=[sys.executable,"-I","-B",str(Path(__file__).resolve()),"--worker",
            "--root",str(root),"--inputs",args.inputs,"--work",str(work),
            "--artifacts",args.artifacts,"--provider",args.provider,
            "--execution-manifest-sha",args.execution_manifest_sha,"--parent-pid",str(os.getpid()),
            "--gate-fd",str(gate_read)]
        state["worker_argv"]=argv;state["worker_creation_attempted"]=True
        state["worker_creation_unknown"]=True;state["spawn_monotonic"]=time.monotonic();checkpoint()
        stdout=(work/"WORKER_STDOUT.txt").open("xb");handles.append(stdout)
        stderr=(work/"WORKER_STDERR.txt").open("xb");handles.append(stderr)
        spawn_call_entered=True
        child=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
                               pass_fds=(gate_read,),start_new_session=True)
        state["worker_creation_returned"]=True;state["worker_creation_unknown"]=False
        state["worker_pid"]=child.pid;checkpoint()
        os.close(gate_read);gate_read=None
        child_id=owned_identity(child,parent);state["worker_identity"]=child_id
        resource.setrlimit(resource.RLIMIT_AS,(PARENT_AS,PARENT_AS))
        resource.setrlimit(resource.RLIMIT_CPU,PARENT_CPU)
        ready_deadline=min(state["spawn_monotonic"]+READY_SECONDS,_ORIGIN+390)
        while not (work/"WORKER_READY.json").exists():
            need(child.poll() is None,"Worker exited before readiness")
            need(time.monotonic()<ready_deadline,"Worker readiness deadline")
            time.sleep(.025)
        ready=strict((work/"WORKER_READY.json").read_bytes())
        need(ready["identity"]==child_id and ready["source_and_inputs"]==before
            and ready["rlimit_as"]==[WORKER_AS,WORKER_AS]
            and ready["rlimit_cpu"]==list(WORKER_CPU)
            and ready["pdeathsig"]==signal.SIGTERM
            and signal.SIGTERM not in ready["blocked_signal_numbers"]
            and ready["sigterm_handler_is_default"] is True,"Owned worker readiness match")
        parent_state=resources()
        need(parent_state["rlimit_as"]==[PARENT_AS,PARENT_AS]
             and parent_state["rlimit_cpu"]==list(PARENT_CPU),"Hardened parent")
        handshake={"request_id":REQUEST,"parent":parent_state,"worker":ready,
            "total_owned_AS_bytes":PARENT_AS+WORKER_AS,"scope":"These two owned processes only; no aggregate platform cgroup claim"}
        write(work/"RESOURCE_HANDSHAKE.json",handshake)
        state["ready_monotonic"]=time.monotonic();state["new_scientific_attempts"]=1
        state["execution_gate_status"]="sending";checkpoint()
        need(os.write(gate_write,b"G")==1,"Single worker gate write")
        state["execution_gate_sent"]=True;state["execution_gate_status"]="sent"
        os.close(gate_write);gate_write=None;checkpoint()
        deadline=min(state["spawn_monotonic"]+WORKER_SECONDS,_ORIGIN+390)
        state["worker_deadline_monotonic"]=deadline;checkpoint()
        while child.poll() is None:
            need(time.monotonic()<deadline,"Owned worker wall deadline")
            time.sleep(.05)
        state["worker_return_code"]=child.wait()
        state["worker_observation_finished_monotonic"]=time.monotonic()
    except BaseException as error:
        state["failures"].append({"phase":"owned_execution","type":type(error).__name__,
                                 "message":str(error),"traceback":traceback.format_exc()})

    finally:
        for fd in (gate_read,gate_write):
            if fd is not None:
                try:os.close(fd)
                except OSError as error:
                    state["failures"].append({"phase":"close_gate","message":str(error)})
        try:
            if child is not None:
                if child.poll() is None and child_id is None:
                    child_id=owned_identity(child,parent);state["worker_identity"]=child_id
                state["cleanup"]=terminate_owned(child,child_id)
                state["owned_worker_reaped"]=child.poll() is not None
                if state["owned_worker_reaped"]:state["worker_return_code"]=child.wait()
            else:
                state["owned_worker_reaped"]=not spawn_call_entered
                state["worker_creation_unknown"]=spawn_call_entered and not state["worker_creation_returned"]
        except BaseException as error:
            state["owned_worker_reaped"]=False
            state["cleanup_failure"]={"type":type(error).__name__,"message":str(error)}
            state["failures"].append({"phase":"cleanup",**state["cleanup_failure"]})
        for handle in handles:
            try:handle.flush();os.fsync(handle.fileno());handle.close()
            except BaseException as error:
                state["failures"].append({"phase":"close_worker_stream","type":type(error).__name__,"message":str(error)})
        try:
            after=verify(args);state["source_input_after"]=after
            state["source_input_unchanged"]=before is not None and before==after
        except BaseException as error:
            state["source_input_unchanged"]=False
            state["failures"].append({"phase":"parent_postflight","type":type(error).__name__,"message":str(error)})
        terminal=None;review=None
        try:
            terminal_path=work/"WORKER_TERMINAL.json"
            if terminal_path.exists():terminal=strict(terminal_path.read_bytes())
            state["worker_terminal"]=terminal
            started=work/"SCIENCE_STARTED.json"
            state["scientific_execution_confirmed"]=started.exists()
            if started.exists():
                marker=strict(started.read_bytes())
                need(marker["identity"]==child_id and marker["resource_gate_verified"] is True,
                     "Actual science-start marker identity")
            review=inspect_science(work);state["stored_terminal_review"]=review
        except BaseException as error:
            state["failures"].append({"phase":"saved_terminal_review","type":type(error).__name__,"message":str(error)})
        terminal_ok=(terminal is not None and terminal.get("identity")==child_id
            and terminal.get("exit_code")==0 and terminal.get("source_and_input_unchanged") is True
            and not terminal.get("failures"))
        state["science_accepted"]=(not state["failures"] and state["source_input_unchanged"]
            and state["owned_worker_reaped"] and state.get("worker_return_code")==0
            and state["execution_gate_sent"] and terminal_ok and review is not None
            and review["accepted"] is True)
        state["status"]="completed" if state["science_accepted"] else "failed"
        state["entry_elapsed_before_archive"]=time.monotonic()-_ORIGIN
        state["worker_creation_call_entered"]=spawn_call_entered
        try:state["parent_terminal_resource"]=resources()
        except BaseException as error:
            state["parent_terminal_resource"]={"unavailable":str(error)}
            state["failures"].append({"phase":"terminal_resource","type":type(error).__name__,"message":str(error)})
            state["science_accepted"]=False;state["status"]="failed"
        try:checkpoint()
        except BaseException as error:
            state["failures"].append({"phase":"terminal_checkpoint","type":type(error).__name__,"message":str(error)})
            state["science_accepted"]=False;state["status"]="failed"
    archive=None
    try:
        need(artifacts is not None,"Artifact slots were not created")
        archive=archive_all(root,work,artifacts)
    except BaseException as error:
        state["science_accepted"]=False;state["status"]="failed"
        state["failures"].append({"phase":"archive","type":type(error).__name__,"message":str(error)})
        checkpoint()
    receipt={"schema":"hepta.hcsn.r14.final-execution-receipt.v1","request_id":REQUEST,
        "wrapper_execution_id":state["execution_id"],"provider":args.provider,
        "source_commit":SCIENCE_COMMIT,"science_accepted":state["science_accepted"],
        "status":state["status"],"worker_creation_attempted":state["worker_creation_attempted"],
        "worker_creation_returned":state["worker_creation_returned"],
        "worker_creation_unknown":state["worker_creation_unknown"],
        "owned_worker_reaped":state["owned_worker_reaped"],
        "scientific_execution_confirmed":state.get("scientific_execution_confirmed",False),
        "execution_gate_sent":state["execution_gate_sent"],
        "worker_return_code":state.get("worker_return_code"),
        "actual_resource":state["parent_terminal_resource"],
        "total_owned_AS_bytes":PARENT_AS+WORKER_AS,"archives":archive,
        "failures":state["failures"],"entry_elapsed_before_receipt":time.monotonic()-_ORIGIN,
        "source_input_unchanged":state["source_input_unchanged"],
        "wrapper_status_identity":ident(work/"WRAPPER_STATUS.json"),
        "field_admission_requires_this_receipt_accepted":True}
    need(len(json.dumps(receipt,sort_keys=True,separators=(",",":"),allow_nan=False).encode())+1<=256*1024,
         "Final receipt metadata budget")
    write(Path(args.artifacts)/"R14_RECEIPT.json",receipt)
    print(json.dumps({"request_id":REQUEST,"accepted":receipt["science_accepted"],
        "wrapper_execution_id":state["execution_id"],"owned_worker_reaped":state["owned_worker_reaped"],
        "receipt":str(Path(args.artifacts)/"R14_RECEIPT.json")},sort_keys=True),flush=True)
    return 0 if receipt["science_accepted"] else 2
def main():
    sys.set_int_max_str_digits(200000)
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",required=True);parser.add_argument("--inputs",required=True)
    parser.add_argument("--work",required=True);parser.add_argument("--artifacts",required=True)
    parser.add_argument("--provider",required=True)
    parser.add_argument("--execution-manifest-sha",required=True)
    parser.add_argument("--worker",action="store_true")
    parser.add_argument("--parent-pid",type=int);parser.add_argument("--gate-fd",type=int)
    args=parser.parse_args()
    try:
        return worker(args) if args.worker else run_parent(args)
    except BaseException as error:
        # Never infer no creation or cleanup from a failure before parent result.
        body={"request_id":REQUEST,"science_accepted":False,"status":"outer_failure",
              "worker":args.worker,"type":type(error).__name__,"message":str(error),
              "traceback":traceback.format_exc(),"entry_elapsed":time.monotonic()-_ORIGIN}
        try:
            target=Path(args.work)
            if _OWNED_WORK is not None and target.resolve()==_OWNED_WORK and target.is_dir():
                write(target/"OUTER_FAILURE.json",body)
        except BaseException:pass
        print(json.dumps(body,sort_keys=True),flush=True)
        return 3
if __name__=="__main__":raise SystemExit(main())
