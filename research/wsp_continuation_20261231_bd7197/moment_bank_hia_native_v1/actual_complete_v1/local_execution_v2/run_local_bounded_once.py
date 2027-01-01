"""One local Q29 science lease; no retries. Independent source review is required."""
import argparse, hashlib, json, os, platform, resource, signal, subprocess, sys, time
from pathlib import Path
ROOT=Path("/workspace/scratch/bd719729a748/recovery_2243/moment_bank_hia_native_v1")
HERE=Path(__file__).resolve().parent
RUN_ID="bd719729-moment-bank-q29-native-v1-once"
def sha(b):return hashlib.sha256(b).hexdigest()
def need(v,m):
    if not v:raise ValueError(m)
def durable(p,b):
    with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    d=os.open(str(p.parent),os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(d)
    finally:os.close(d)
def js(p,v):durable(p,(json.dumps(v,indent=2,sort_keys=True)+"\n").encode())
def main():
    ap=argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--admission",type=Path,required=True)
    ap.add_argument("--admission-sha256",required=True)
    args=ap.parse_args()
    ar=args.admission.read_bytes();need(sha(ar)==args.admission_sha256,"Admission hash")
    a=json.loads(ar)
    need(a["execution_id"]==RUN_ID and a["admitted"] is True,"Execution scope")
    need(a["maximum_native_calls"]==4 and a["production_adoption_count"]==0,"Budget")
    need(a["external_wall_seconds"]==35 and a["external_kill_grace_seconds"]==2,"Deadline")
    md=HERE/"LOCAL_METADATA.json";mr=md.read_bytes();m=json.loads(mr)
    need(sha(mr)==a["local_metadata_sha256"],"New local metadata")
    need(sys.executable==m["python_executable"] and sys.version==m["python_version"],"Python binding")
    need(platform.platform()==m["platform"] and platform.machine()==m["machine"] and sys.byteorder==m["byteorder"],"Platform binding")
    need(sha(Path(sys.executable).read_bytes())==m["python_executable_sha256"],"Interpreter bytes")
    need(sha(Path(m["timeout_executable"]).read_bytes())==m["timeout_executable_sha256"],"OS deadline guard bytes")
    need(sha((ROOT/"SOURCE_FREEZE.json").read_bytes())==a["source_freeze_sha256"]==m["source_freeze_sha256"],"Original freeze")
    need(not (ROOT/"actual_once").exists(),"No previous worker execution")
    rr=ROOT/a["independent_source_review"]["path"];rb=rr.read_bytes();rv=json.loads(rb)
    need(len(rb)==a["independent_source_review"]["bytes"] and sha(rb)==a["independent_source_review"]["sha256"],"Review identity")
    need(rv["review_pass"] is True and rv["local_metadata_sha256"]==sha(mr),"Local review")
    need(rv["outer_wrapper_sha256"]==sha(Path(__file__).read_bytes()),"Reviewed wrapper")
    need(rv["source_freeze_sha256"]==m["source_freeze_sha256"],"Reviewed original freeze")
    cpu=m["selected_cpu"];need(cpu in os.sched_getaffinity(0),"CPU available")
    out=HERE/"actual_once";out.mkdir(exist_ok=False)
    js(out/"DISPATCH_INTENT.json",dict(execution_id=RUN_ID,admission_sha256=sha(ar),planned_native_calls=4,
        local_metadata_sha256=sha(mr),outer_wrapper_sha256=sha(Path(__file__).read_bytes()),
        source_freeze_sha256=m["source_freeze_sha256"],root_pid=os.getpid(),cpu=cpu,
        original_colab_stage0_status="UNKNOWN; source writer only; not replayed",production_adoption_count=0))
    durable(out/"ADMISSION_CONSUMED.json",ar);durable(out/"LOCAL_METADATA_CONSUMED.json",mr)
    durable(out/"REVIEW_CONSUMED.json",rb)
    def limits():
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        resource.setrlimit(resource.RLIMIT_CPU,(25,25))
        resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
        os.sched_setaffinity(0,{cpu})
    cmd=[m["timeout_executable"],"--signal=TERM","--kill-after=2s","35s",sys.executable,"-I","-B",str(ROOT/"source/run_native_once.py"),"--admission",str(args.admission),"--admission-sha256",sha(ar)]
    terminal=dict(schema="hepta.moment-bank-q29.local-external-terminal.v1",execution_id=RUN_ID,
        process_started=False,reaped=False,returncode=None,timed_out=False,term_sent=False,kill_sent=False,
        scientific_pass=False,production_adoption_count=0)
    started=time.monotonic();proc=None
    try:
        with (out/"stdout.txt").open("xb") as stdout,(out/"stderr.txt").open("xb") as stderr:
            proc=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,cwd=ROOT,
                env={"PATH":os.defpath,"LANG":"C.UTF-8","LC_ALL":"C.UTF-8","PYTHONDONTWRITEBYTECODE":"1"},
                start_new_session=True,preexec_fn=limits)
            terminal.update(process_started=True,pid=proc.pid,pgid=proc.pid)
            js(out/"PROCESS_STARTED.json",dict(pid=proc.pid,pgid=proc.pid,argv=cmd,seconds_since_dispatch=time.monotonic()-started))
            try:code=proc.wait(timeout=max(0.0,35-(time.monotonic()-started)))
            except subprocess.TimeoutExpired:
                terminal["timed_out"]=True
                try:os.killpg(proc.pid,signal.SIGTERM);terminal["term_sent"]=True
                except ProcessLookupError:pass
                try:code=proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    try:os.killpg(proc.pid,signal.SIGKILL);terminal["kill_sent"]=True
                    except ProcessLookupError:pass
                    code=proc.wait(timeout=2)
            terminal.update(reaped=True,returncode=code)
            if code==124:terminal["timed_out"]=True
    except BaseException as exc:
        terminal.update(error_type=type(exc).__name__,error=str(exc))
        if proc is not None and proc.poll() is None:
            try:os.killpg(proc.pid,signal.SIGKILL);terminal["kill_sent"]=True
            except ProcessLookupError:pass
            try:terminal.update(returncode=proc.wait(timeout=2),reaped=True)
            except subprocess.TimeoutExpired:pass
    finally:
        terminal["external_elapsed_seconds"]=time.monotonic()-started
        result=ROOT/"actual_once/RESULT.json"
        if result.exists():
            raw=result.read_bytes();terminal.update(result_bytes=len(raw),result_sha256=sha(raw))
            try:
                value=json.loads(raw)
                terminal.update(worker_status=value.get("status"),native_call_attempts=value.get("native_call_attempts"),
                    native_call_returns=value.get("native_call_returns"))
                terminal["scientific_pass"]=bool(terminal["reaped"] and terminal["returncode"]==0 and not terminal["timed_out"] and
                    value.get("scientific_qualification_pass") is True and value.get("native_call_attempts")==4 and value.get("native_call_returns")==4)
            except (ValueError,TypeError):terminal["result_parse_failed"]=True
        terminal["external_elapsed_seconds"]=time.monotonic()-started
        terminal["within_external_budget"]=terminal["external_elapsed_seconds"]<=35
        terminal["scientific_pass"]=bool(terminal["scientific_pass"] and terminal["within_external_budget"] and "error_type" not in terminal)
        terminal["deadline_guard"]="GNU timeout 35s, TERM then KILL after 2s; separately owned process group"
        js(out/"EXTERNAL_TERMINAL.json",terminal)
    print(json.dumps(terminal,sort_keys=True))
    return 0 if terminal["scientific_pass"] else 1
if __name__=="__main__":sys.exit(main())
