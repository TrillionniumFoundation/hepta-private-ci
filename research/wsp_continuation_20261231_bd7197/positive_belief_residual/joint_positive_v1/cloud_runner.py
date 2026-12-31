"""Frozen one-execution cloud supervisor. BUNDLE_B64 is provided by the payload builder."""
from datetime import datetime, timezone
import base64, hashlib, io, json, os, signal, subprocess, sys, time, traceback, zipfile
from pathlib import Path
START=time.perf_counter()
OUT=Path.cwd().resolve()
ROOT=OUT/"joint_positive_bd719729_v1"
ARTIFACT=OUT/"JOINT_POSITIVE_RESULT.zip"
RECEIPT=OUT/"JOINT_POSITIVE_RECEIPT.json"
def sha(raw):return hashlib.sha256(raw).hexdigest()
def write(path,data):
    raw=(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode()
    with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return sha(raw)
def alarm(sig,frame):raise TimeoutError("240-second frozen supervisor deadline")
signal.signal(signal.SIGALRM,alarm)
signal.alarm(240)
record=dict(schema="hepta.hcsn.joint-positive-cloud-supervisor.bd719729.v1",
 utc=datetime.now(timezone.utc).isoformat(),science_started=False,scientific_retry_count=0,
 scientific_timeout_seconds=180,supervisor_timeout_seconds=240,child_exit_code=None)
child=None
try:
    if ROOT.exists() or ARTIFACT.exists() or RECEIPT.exists():raise RuntimeError("Refuse to reuse an existing execution directory")
    ROOT.mkdir()
    raw=base64.b64decode(BUNDLE_B64,validate=True)
    record["bundle_sha256"]=sha(raw)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for entry in z.infolist():
            p=Path(entry.filename)
            if p.is_absolute() or ".." in p.parts or entry.is_dir():raise ValueError("Unexpected bundle member")
            destination=ROOT/p
            destination.parent.mkdir(parents=True,exist_ok=True)
            with destination.open("xb")as f:f.write(z.read(entry))
    freeze=json.loads((ROOT/"SOURCE_FREEZE.json").read_text())
    for name,expected in freeze["source_sha256"].items():
        if sha((ROOT/name).read_bytes())!=expected:raise ValueError("Frozen source mismatch "+name)
    record["source_freeze_sha256"]=sha((ROOT/"SOURCE_FREEZE.json").read_bytes())
    protocol=json.loads((ROOT/"PROTOCOL.json").read_text())
    if protocol["resources"]["scientific_timeout_seconds"]!=180 or protocol["max_lp_calls"]!=2:
        raise ValueError("Frozen resource/unit mismatch")
    if hasattr(os,"sched_getaffinity"):
        before=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{before[0]})
        record["supervisor_affinity"]=sorted(os.sched_getaffinity(0))
    env=os.environ.copy()
    env.update(HCSN_EXECUTION_PROVIDER="HeptaRuntime Colab CPU")
    for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):env[key]="1"
    command=[sys.executable,"-B",str(ROOT/"joint_positive.py"),"--output-directory",str(ROOT/"science")]
    record["child_python"]=sys.executable
    record["science_started"]=True
    record["child_started_utc"]=datetime.now(timezone.utc).isoformat()
    child_start=time.perf_counter()
    with (ROOT/"science.stdout").open("xb")as stdout,(ROOT/"science.stderr").open("xb")as stderr:
        child=subprocess.Popen(command,cwd=ROOT,env=env,stdout=stdout,stderr=stderr,start_new_session=True)
        record["child_pid"]=child.pid
        try:record["child_exit_code"]=child.wait(timeout=180)
        except subprocess.TimeoutExpired:
            record["scientific_timeout_reached"]=True
            os.killpg(child.pid,signal.SIGTERM)
            try:child.wait(timeout=3)
            except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=3)
            record["child_exit_code"]=child.returncode
    record["scientific_process_seconds"]=time.perf_counter()-child_start
    record["status"]="child_terminal"
except BaseException as exc:
    record.update(status="supervisor_failure",error_type=type(exc).__name__,error=str(exc),traceback=traceback.format_exc())
    if child is not None and child.poll() is None:
        try:os.killpg(child.pid,signal.SIGKILL);child.wait(timeout=3)
        except Exception as cleanup:record["cleanup_error"]=str(cleanup)
finally:
    signal.alarm(0)
    record["supervisor_seconds"]=time.perf_counter()-START
    if ROOT.is_dir():
        result=ROOT/"science/RESULT.json"
        if result.is_file():
            record["result_sha256"]=sha(result.read_bytes())
            try:
                r=json.loads(result.read_text())
                record["scientific_summary"]={k:r.get(k)for k in ("execution_id","status","lp_call_attempts","all_two_lp_attempted","accepted_stored_fields","elapsed_seconds","peak_rss_bytes")}
                record["solver_summary"]={name:dict(status=v.get("solver_status"),success=v.get("solver_success"),phase=v.get("phase"),accepted=v.get("stored_check",{}).get("accepted"),cost_upper=v.get("stored_check",{}).get("actual_cost_upper"),candidate_sha256=v.get("candidate_array_sha256"))for name,v in r.get("probes",{}).items()}
            except Exception as error:record["result_parse_error"]=str(error)
        write(ROOT/"CLOUD_EXECUTION.json",record)
        inventory={}
        with ARTIFACT.open("xb")as sink:
            with zipfile.ZipFile(sink,"w",zipfile.ZIP_DEFLATED,compresslevel=6)as z:
                for path in sorted(ROOT.rglob("*")):
                    if path.is_symlink():raise ValueError("Unexpected artifact symlink")
                    if path.is_file():
                        name=path.relative_to(ROOT).as_posix();raw=path.read_bytes()
                        inventory[name]=dict(bytes=len(raw),sha256=sha(raw));z.writestr(name,raw)
        record["artifact_sha256"]=sha(ARTIFACT.read_bytes())
        record["artifact_bytes"]=ARTIFACT.stat().st_size
        record["artifact_inventory"]=inventory
    write(RECEIPT,record)
    print(json.dumps({k:v for k,v in record.items()if k!="artifact_inventory"},sort_keys=True),flush=True)
