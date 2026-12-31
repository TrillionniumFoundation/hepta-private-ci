"""Bounded independent process for the frozen R13 saved-arithmetic compiler."""
import os, resource, sys, time, signal
MIB=1024**2
START=time.monotonic()
signal.signal(signal.SIGALRM,signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM})
signal.setitimer(signal.ITIMER_REAL,25.0,0.0)
if 0 not in os.sched_getaffinity(0):
    raise SystemExit("CPU0 unavailable: no compiler launch")
os.sched_setaffinity(0,{0})
resource.setrlimit(resource.RLIMIT_AS,(64*MIB,256*MIB))
resource.setrlimit(resource.RLIMIT_CPU,(25,25))
resource.setrlimit(resource.RLIMIT_FSIZE,(16*MIB,16*MIB))
import argparse, base64, ctypes, hashlib, json, subprocess, traceback, uuid, zlib
from pathlib import Path
REQUEST="hcsn-joint-rate-fano-compile-r13-20261231-v1"
PERSISTENT_ROOTS={
 "local":"/workspace/scratch/3c210f35677b",
 "rog":"/home/qian-qi/work/hcsn-audit-3c210f35677b",
 "colab":"/content/hcsn-audit-3c210f35677b",
 "kaggle":"/kaggle/working/hcsn-audit-3c210f35677b"}
PINS={"r11":(179016,"3adad43f9fd0fddd808657c9c45320b4ec0b6b6ef095cc9a9d2b4cdf06f8f3fa"),
      "newton":(597456,"38028d60ff7bf162b5291ac9eeff89909b67d6df3bcf313ef1b6edaa4c27e30d")}
def require(ok,message):
    if not ok: raise ValueError(message)
def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(65536),b""): h.update(chunk)
    return h.hexdigest()
def save(path,value):
    raw=(json.dumps(value,indent=2,allow_nan=False)+"\n").encode()
    require(len(raw)<=2*MIB,"Bounded wrapper record")
    temporary=path.with_suffix(".pending")
    with temporary.open("wb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    os.replace(temporary,path)
    require(path.read_bytes()==raw,"Wrapper record readback")
def process_identity(pid):
    s=Path("/proc")/str(pid)/"stat"
    fields=s.read_text().rsplit(")",1)[1].split()
    return dict(pid=pid,ppid=int(fields[1]),pgid=int(fields[2]),start_ticks=int(fields[19]))
def filesystem_for(path):
    matches=[]
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        before,after=line.split(" - ",1)
        encoded=before.split()[4]
        for escaped,plain in (("\\040"," "),("\\011","\t"),("\\012","\n"),("\\134","\\")):
            encoded=encoded.replace(escaped,plain)
        mount=Path(encoded)
        if path==mount or path.is_relative_to(mount):
            matches.append((len(mount.parts),str(mount),after.split()[0]))
    require(matches,"No filesystem identity for persistent root")
    longest=max(row[0] for row in matches)
    selected=[row for row in matches if row[0]==longest]
    require(len({row[2] for row in selected})==1,"Ambiguous overmounted filesystem type")
    _,mount,kind=selected[-1]
    require(kind not in ("tmpfs","ramfs"),"RAM filesystem cannot be the original artifact store")
    return dict(mount=mount,type=kind)
def child_setup(parent):
    os.sched_setaffinity(0,{0})
    resource.setrlimit(resource.RLIMIT_AS,(192*MIB,192*MIB))
    resource.setrlimit(resource.RLIMIT_CPU,(20,25))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16*MIB,16*MIB))
    libc=ctypes.CDLL(None,use_errno=True)
    require(libc.prctl(1,signal.SIGKILL,0,0,0)==0,"PDEATHSIG set")
    actual=ctypes.c_int()
    require(libc.prctl(2,ctypes.byref(actual),0,0,0)==0 and actual.value==signal.SIGKILL,
            "PDEATHSIG readback")
    require(os.getppid()==parent,"Parent exited before exec")
def stop_owned(child,identity,status):
    if child.poll() is not None:
        child.wait(); return True
    try:
        live=process_identity(child.pid)
    except FileNotFoundError:
        child.wait(timeout=.5); return True
    require(live["ppid"]==os.getpid() and live["pgid"]==child.pid,
            "Cleanup only current direct child group")
    if identity is not None:
        require(live["start_ticks"]==identity["start_ticks"],"Cleanup PID identity changed")
    else:
        status["late_child_identity"]=live
    try: os.killpg(child.pid,signal.SIGKILL)
    except ProcessLookupError: pass
    child.wait(timeout=.5)
    return child.poll() is not None

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--compiler",required=True)
    parser.add_argument("--manifest",required=True)
    parser.add_argument("--manifest-sha256",required=True)
    parser.add_argument("--source-commit",required=True)
    parser.add_argument("--r11",required=True)
    parser.add_argument("--newton",required=True)
    parser.add_argument("--run-directory",required=True)
    parser.add_argument("--provider",choices=tuple(PERSISTENT_ROOTS),required=True)
    parser.add_argument("--persistent-root",required=True)
    args=parser.parse_args()
    require(args.persistent_root==PERSISTENT_ROOTS[args.provider],"Frozen provider/root pair required")
    persistent=Path(args.persistent_root)
    require(persistent.is_dir() and persistent.resolve()==persistent,"Existing canonical persistent root required")
    run=Path(args.run_directory).resolve()
    require(run!=persistent and run.is_relative_to(persistent),"Output must resolve inside the frozen root")
    filesystem=filesystem_for(run)
    require(not run.exists(),"Existing execution: recover it, never repeat")
    run.mkdir(parents=True)
    status=dict(schema="hepta.hcsn.r13.local-wrapper.v1",request_id=REQUEST,
        wrapper_execution_id=str(uuid.uuid4()),accepted=False,status="preflight",
        source_commit=args.source_commit,execution_provider=args.provider,
        persistent_root=str(persistent),output_directory=str(run),filesystem=filesystem,
        compiler_creation_attempted=False,
        compiler_creation_returned=False,compiler_creation_unknown=False,
        owned_worker_reaped=False,cleanup_failure=None,postflight_failures=[],
        compiler_launches=0,science_repetitions=0,runtime_adopted=False,
        parent_resources=dict(affinity=sorted(os.sched_getaffinity(0)),
            rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
            rlimit_cpu=list(resource.getrlimit(resource.RLIMIT_CPU)),
            peak_total_address_space_soft_limit_bytes=256*MIB,
            worker_address_space_soft_and_hard_bytes=192*MIB,
            external_wall_seconds=25))
    child=None; identity=None; manifest=None; envelope=None
    compiler=Path(args.compiler).resolve(); mp=Path(args.manifest).resolve()
    inputs={k:Path(getattr(args,k)).resolve() for k in PINS}
    result_path=run/"output"/"RESULTS.json"
    stdout_path,stderr_path=run/"STDOUT.log",run/"STDERR.log"
    remaining=signal.getitimer(signal.ITIMER_REAL)[0]
    require(remaining>0 and time.monotonic()-START<25,"Outer preparation deadline")
    try:
        require(len(args.source_commit)==40 and all(c in "0123456789abcdef" for c in args.source_commit),
                "Frozen commit required")
        require(mp.stat().st_size<32768 and digest(mp)==args.manifest_sha256,"Manifest identity")
        manifest=json.loads(mp.read_bytes())
        require(manifest["request_id"]==REQUEST,"Manifest request")
        expected=manifest["source_files"]
        require(compiler.stat().st_size==expected["compile_saved.py"]["bytes"]
                and digest(compiler)==expected["compile_saved.py"]["sha256"],"Compiler identity")
        here=Path(__file__).resolve()
        require(here.stat().st_size==expected["run_isolated.py"]["bytes"]
                and digest(here)==expected["run_isolated.py"]["sha256"],"Wrapper identity")
        status["source_sha256_before"]={p:digest(f) for p,f in (
            ("compile_saved.py",compiler),("run_isolated.py",here),("manifest",mp))}
        for key,path in inputs.items():
            require(path.is_file() and path.stat().st_size==PINS[key][0] and digest(path)==PINS[key][1],
                    "Pinned input "+key)
        stat=os.statvfs(run)
        require(stat.f_bavail*stat.f_frsize>=16*MIB,"Persistent free space")
        status["output_free_bytes_before"]=stat.f_bavail*stat.f_frsize
        require(time.monotonic()-START<4,"Preflight uses worker budget")
        status["status"]="compiler_starting"
        status["compiler_creation_attempted"]=True
        save(run/"WRAPPER_STATUS.json",status)
        command=[sys.executable,"-B",str(compiler),"--r11",str(inputs["r11"]),
            "--newton",str(inputs["newton"]),"--output",str(run/"output"),
            "--source-sha256",expected["compile_saved.py"]["sha256"],
            "--source-commit",args.source_commit]
        status["command"]=command
        try:
            with stdout_path.open("xb") as out,stderr_path.open("xb") as err:
                child=subprocess.Popen(command,stdout=out,stderr=err,stdin=subprocess.DEVNULL,
                    start_new_session=True,preexec_fn=lambda parent=os.getpid():child_setup(parent))
                status["compiler_creation_returned"]=True
                status["compiler_launches"]=1
                status["worker_pid"]=child.pid
                try: identity=process_identity(child.pid); status["worker_identity"]=identity
                except FileNotFoundError: status["identity_capture"]="already_exited"
                save(run/"WRAPPER_STATUS.json",status)
                child.wait(timeout=max(.01,24-(time.monotonic()-START)))
        except BaseException:
            if child is None:
                status["compiler_creation_unknown"]=True
            raise
        status["worker_returncode"]=child.returncode
        status["status"]="collecting"
    except BaseException as error:
        status["failure"]=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
        status["status"]="failed"
    finally:
        try:
            if child is not None:
                status["owned_worker_reaped"]=stop_owned(child,identity,status)
                status["worker_returncode"]=child.returncode
            else:
                status["owned_worker_reaped"]=not status["compiler_creation_attempted"]
        except BaseException as error:
            status["owned_worker_reaped"]=False
            status["cleanup_failure"]=dict(type=type(error).__name__,message=str(error))
        try:
            for key,path in inputs.items():
                require(path.stat().st_size==PINS[key][0] and digest(path)==PINS[key][1],"Postflight "+key)
            require(manifest is not None,"No manifest admitted")
            require(digest(compiler)==manifest["source_files"]["compile_saved.py"]["sha256"],"Compiler postflight")
            require(digest(Path(__file__).resolve())==manifest["source_files"]["run_isolated.py"]["sha256"],
                    "Wrapper postflight")
            require(digest(mp)==args.manifest_sha256,"Manifest postflight")
            status["input_and_source_postflight"]=True
        except BaseException as error:
            status["input_and_source_postflight"]=False
            status["postflight_failures"].append(dict(type=type(error).__name__,message=str(error)))
    artifacts=[]
    try:
        if stdout_path.exists():
            require(stdout_path.stat().st_size<=131072,"Worker stdout bound")
            stdout=stdout_path.read_bytes()
            if stdout:
                envelope=json.loads(stdout)
                require(envelope["request_id"]==REQUEST and envelope["runtime_adopted"] is False,
                        "Compiler terminal identity")
        if stderr_path.exists():
            require(stderr_path.stat().st_size<=65536,"Worker stderr bound")
        if result_path.exists():
            raw=result_path.read_bytes()
            require(len(raw)<=MIB,"Original result bound")
            result=json.loads(raw)
            require(result["request_id"]==REQUEST,"Result request")
            compressed=zlib.compress(raw,9)
            require(len(compressed)<=49152,"Immediate original result transport bound")
            status["original_result"]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
                compressed_bytes=len(compressed),compressed_sha256=hashlib.sha256(compressed).hexdigest(),
                zlib_base64=base64.b64encode(compressed).decode())
            if envelope is not None:
                require(envelope["result_bytes"]==len(raw)
                        and envelope["result_sha256"]==hashlib.sha256(raw).hexdigest()
                        and envelope["execution_id"]==result["execution_id"],"Same original result terminal")
                packed=base64.b64decode(envelope["result_zlib_base64"],validate=True)
                decoder=zlib.decompressobj()
                unpacked=decoder.decompress(packed,MIB+1)
                require(len(unpacked)<=MIB and decoder.eof and not decoder.unused_data
                        and not decoder.unconsumed_tail and unpacked==raw,"Exact bounded worker result transport")
            status["compiler_execution_id"]=result["execution_id"]
            status["compiler_accepted"]=result["accepted"]
            status["compiler_checks"]=result["checks"]
            status["compiler_counts"]=result["counts"]
            for row in result["writes"]:
                if not row["completed"]: continue
                path=run/"output"/row["name"]
                require(path.is_file() and path.stat().st_size<=16,"Actual field bound")
                value=path.read_bytes()
                require(hashlib.sha256(value).hexdigest()==row["sha256_expected"],"Stored field digest")
                artifacts.append(dict(name=row["name"],bytes=len(value),
                    sha256=hashlib.sha256(value).hexdigest(),base64=base64.b64encode(value).decode()))
        else:
            status["compiler_accepted"]=False
        status["actual_parameter_files"]=artifacts
    except BaseException as error:
        status["postflight_failures"].append(dict(stage="result_transport",
            type=type(error).__name__,message=str(error),traceback=traceback.format_exc()))
    for path in (stdout_path,stderr_path):
        if path.exists():
            status[path.name]=dict(bytes=path.stat().st_size,sha256=digest(path))
    status["seconds_before_final_write"]=time.monotonic()-START
    usage=resource.getrusage(resource.RUSAGE_SELF)
    children=resource.getrusage(resource.RUSAGE_CHILDREN)
    status["parent_rusage"]=dict(user_seconds=usage.ru_utime,system_seconds=usage.ru_stime,
        maximum_rss_bytes=usage.ru_maxrss*1024)
    status["worker_rusage"]=dict(user_seconds=children.ru_utime,system_seconds=children.ru_stime,
        maximum_rss_bytes=children.ru_maxrss*1024)
    status["outer_timer_remaining_before_final_write"]=signal.getitimer(signal.ITIMER_REAL)[0]
    status["accepted"]=(
        status.get("compiler_accepted") is True and envelope is not None and envelope["accepted"] is True
        and status["compiler_creation_returned"] and not status["compiler_creation_unknown"]
        and status.get("worker_returncode")==0 and status["owned_worker_reaped"]
        and status["cleanup_failure"] is None and not status["postflight_failures"]
        and status.get("input_and_source_postflight") is True and "failure" not in status
        and status["compiler_launches"]==1 and status["seconds_before_final_write"]<25
        and os.sched_getaffinity(0)=={0}
        and resource.getrlimit(resource.RLIMIT_AS)==(64*MIB,256*MIB))
    status["status"]="completed" if status["accepted"] else "failed"
    status["runtime_adopted"]=False
    save(run/"WRAPPER_STATUS.json",status)
    print(json.dumps(status,allow_nan=False),flush=True)
    # The inherited 25-second kernel timer remains armed through interpreter exit.
    return 0 if status["accepted"] else 1
if __name__=="__main__":
    raise SystemExit(main())
