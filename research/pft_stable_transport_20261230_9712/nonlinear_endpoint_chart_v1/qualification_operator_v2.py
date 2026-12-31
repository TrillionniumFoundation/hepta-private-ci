"""One bounded qualification child; no retries or scientific fallback."""
import hashlib, json, os, resource, signal, subprocess, sys, time
from pathlib import Path

BASE=Path(__file__).resolve().parent
OUT=BASE/"qualification_v2"
PFILE=BASE/"QUALIFICATION_PROTOCOL_V2.json"
P=json.loads(PFILE.read_text())
if OUT.exists():
    raise RuntimeError("qualification output already exists")
OUT.mkdir()
t0=time.perf_counter()
errors=[]
def snapshot_sources(phase):
    result={}
    for name,item in P["sources"].items():
        try:
            with (BASE/name).open("rb") as stream:
                raw=stream.read(item["bytes"]+1)
            found=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
            result[name]=found
            if found!=item:
                errors.append(dict(phase=phase,source=name,type="SourceMismatch"))
        except BaseException as exc:
            result[name]=None
            errors.append(dict(phase=phase,source=name,type=type(exc).__name__,
                               message=str(exc)))
    return result
before=snapshot_sources("before")
cpu=min(os.sched_getaffinity(0))
env={k:v for k,v in os.environ.items() if k in ("PATH","LANG","LC_ALL","TMPDIR")}
env.update(OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",
           PYTHONHASHSEED="0")
def constrain():
    os.sched_setaffinity(0,{cpu})
    resource.setrlimit(resource.RLIMIT_AS,(512*1024*1024,512*1024*1024))
    resource.setrlimit(resource.RLIMIT_CPU,(30,31))
    resource.setrlimit(resource.RLIMIT_FSIZE,(2*1024*1024,2*1024*1024))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
proc=None
status="launch_failed"
killed=False
terminal=False
error=None
usage0=resource.getrusage(resource.RUSAGE_CHILDREN)
try:
    if errors:
        raise RuntimeError("source preflight failed")
    with (OUT/"STDOUT.txt").open("wb") as stdout,(OUT/"STDERR.txt").open("wb") as stderr:
        proc=subprocess.Popen([sys.executable,"-I","-B",str(BASE/"test_quadratic_chart.py"),str(OUT)],
                              stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
                              cwd=str(BASE),env=env,start_new_session=True,preexec_fn=constrain)
        try:
            proc.wait(timeout=40)
        except subprocess.TimeoutExpired:
            killed=True
            try:
                os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
        terminal=proc.poll() is not None
        status="completed" if terminal and proc.returncode==0 and not killed else (
            "failed" if terminal else "terminal_unknown")
except BaseException as exc:
    error=dict(type=type(exc).__name__,message=str(exc))
finally:
    if proc is not None and proc.poll() is None:
        killed=True
        try:
            os.killpg(proc.pid,signal.SIGKILL)
        except ProcessLookupError:
            pass
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            pass
    terminal=proc is not None and proc.poll() is not None
    if not terminal and proc is not None:
        status="terminal_unknown"
usage=resource.getrusage(resource.RUSAGE_CHILDREN)
after=snapshot_sources("after")
same=before==after==P["sources"]
controls=None
try:
    path=OUT/"CONTROLS.json"
    if path.exists():
        with path.open("rb") as stream:
            raw=stream.read(2*1024*1024+1)
        if len(raw)>2*1024*1024:
            raise ValueError("control output exceeds size bound")
        controls=json.loads(raw)
        if type(controls) is not dict:
            raise ValueError("control output is not an object")
except BaseException as exc:
    errors.append(dict(phase="control_read",type=type(exc).__name__,message=str(exc)))
valid=(status=="completed" and same and not errors and controls is not None
       and controls.get("passed")==12 and controls.get("attempted")==12
       and controls.get("limits",{}).get("cpu_affinity")==[cpu]
       and controls.get("limits",{}).get("RLIMIT_AS")==[536870912,536870912]
       and controls.get("limits",{}).get("RLIMIT_CPU")==[30,31])
outputs={}
try:
    for path in sorted(OUT.iterdir()):
        if path.is_file():
            with path.open("rb") as stream:
                raw=stream.read(2*1024*1024+1)
            if len(raw)>2*1024*1024:
                raise ValueError("output exceeds size bound: "+path.name)
            outputs[path.name]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
except BaseException as exc:
    errors.append(dict(phase="output_inventory",type=type(exc).__name__,message=str(exc)))
    valid=False
receipt=dict(schema="hepta.nonlinear-endpoint.qualification-operator.v2",
             protocol_sha256=hashlib.sha256(PFILE.read_bytes()).hexdigest(),
             status=status,result_valid=valid,exit_code=proc.returncode if proc else None,
             child_terminal_confirmed=terminal,kill_attempted=killed,error=error,validation_errors=errors,
             sources_before=before,sources_after=after,sources_unchanged=same,
             outputs=outputs,
             resources=dict(wall_seconds=time.perf_counter()-t0,
                            cpu_user_seconds=usage.ru_utime-usage0.ru_utime if terminal else None,
                            cpu_system_seconds=usage.ru_stime-usage0.ru_stime if terminal else None,
                            peak_rss_kib=usage.ru_maxrss if terminal else None),
             wall_scope="source-before through output inventory; excludes receipt serialization",
             cpu_scope="complete child only when reaped; otherwise full cost is unknown",
             complete_child_cost_available=terminal,
             observed_reaped_cpu=dict(user_seconds=usage.ru_utime-usage0.ru_utime,
                                      system_seconds=usage.ru_stime-usage0.ru_stime),
             process_starts=1 if proc is not None else 0,retries=0)
try:
    (OUT/"OPERATOR_RECEIPT.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
except BaseException as exc:
    print(json.dumps(dict(receipt_write_error=type(exc).__name__,retained_receipt=receipt),sort_keys=True))
    valid=False
print(json.dumps(dict(status=status,valid=valid,resources=receipt["resources"]),sort_keys=True))
sys.exit(0 if valid else 1)

