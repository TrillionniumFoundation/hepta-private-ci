"""One bounded qualification child; no retries or scientific fallback."""
import hashlib, json, os, resource, signal, subprocess, sys, time
from pathlib import Path

BASE=Path(__file__).resolve().parent
OUT=BASE/"qualification_v1"
PFILE=BASE/"QUALIFICATION_PROTOCOL_V1.json"
P=json.loads(PFILE.read_text())
if OUT.exists():
    raise RuntimeError("qualification output already exists")
OUT.mkdir()
t0=time.perf_counter()
before={}
for name,item in P["sources"].items():
    raw=(BASE/name).read_bytes()
    found=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    if found!=item:
        raise RuntimeError("source mismatch: "+name)
    before[name]=found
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
after={}
for name in P["sources"]:
    path=BASE/name
    if path.exists():
        raw=path.read_bytes()
        after[name]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    else:
        after[name]=None
same=before==after
controls=None
if (OUT/"CONTROLS.json").exists():
    controls=json.loads((OUT/"CONTROLS.json").read_text())
valid=(status=="completed" and same and controls is not None
       and controls.get("passed")==12 and controls.get("attempted")==12
       and controls.get("limits",{}).get("cpu_affinity")==[cpu]
       and controls.get("limits",{}).get("RLIMIT_AS")==[536870912,536870912]
       and controls.get("limits",{}).get("RLIMIT_CPU")==[30,31])
outputs={}
for path in sorted(OUT.iterdir()):
    if path.is_file():
        raw=path.read_bytes()
        outputs[path.name]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
receipt=dict(schema="hepta.nonlinear-endpoint.qualification-operator.v1",
             protocol_sha256=hashlib.sha256(PFILE.read_bytes()).hexdigest(),
             status=status,result_valid=valid,exit_code=proc.returncode if proc else None,
             child_terminal_confirmed=terminal,kill_attempted=killed,error=error,
             sources_before=before,sources_after=after,sources_unchanged=same,
             outputs=outputs,
             resources=dict(wall_seconds=time.perf_counter()-t0,
                            cpu_user_seconds=usage.ru_utime-usage0.ru_utime,
                            cpu_system_seconds=usage.ru_stime-usage0.ru_stime,
                            peak_rss_kib=usage.ru_maxrss if terminal else None),
             wall_scope="source-before through output inventory; excludes receipt serialization",
             cpu_scope="single complete child including qualification and result serialization",
             process_starts=1 if proc is not None else 0,retries=0)
(OUT/"OPERATOR_RECEIPT.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
print(json.dumps(dict(status=status,valid=valid,resources=receipt["resources"]),sort_keys=True))
sys.exit(0 if valid else 1)

