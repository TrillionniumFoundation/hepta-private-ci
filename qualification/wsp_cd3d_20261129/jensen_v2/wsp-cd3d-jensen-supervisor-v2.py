"""Single-execution bounded supervisor for V2 pure controls or one gallery audit."""
from __future__ import annotations
import hashlib
import json
import os
import resource
import signal
import subprocess
import sys
import time
from pathlib import Path

BASE=Path("/home/qq/.local/share/hepta-research")
PROTOCOL=BASE/"wsp-cd3d-jensen-protocol-v2.json"
ALGORITHM=BASE/"wsp-cd3d-jensen-bounds-v2.py"
CONTROLS=BASE/"wsp-cd3d-jensen-controls-v2.py"
REVIEW=BASE/"wsp-cd3d-jensen-peer-review-v2.json"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def create(path, raw):
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    with os.fdopen(fd,"wb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())

def write_json(path, data):
    create(path,(json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())

def checked_file(path, item):
    raw=path.read_bytes()
    if len(raw)!=item["bytes"] or sha(raw)!=item["sha256"]:
        raise RuntimeError("frozen source differs: "+str(path))
    return {"path":str(path),"bytes":len(raw),"sha256":sha(raw)}

def main():
    if len(sys.argv)!=2 or sys.argv[1] not in ("controls","science"):
        raise SystemExit("controls or science required")
    mode=sys.argv[1]
    protocol_raw=PROTOCOL.read_bytes()
    p=json.loads(protocol_raw)
    if p["schema"]!="hepta.fixed_gallery.jensen_protocol.v2" or p["study_id"]!="cd3d-jensen-v2":
        raise RuntimeError("frozen protocol identity")
    pinned={}
    for name,item in p["sources"].items():
        pinned[name]=checked_file(BASE/name,item)
    review_raw=REVIEW.read_bytes()
    review=json.loads(review_raw)
    if (review["status"]!="APPROVED_FINITE_SOURCE_AND_PROTOCOL"
            or review["protocol_sha256"]!=sha(protocol_raw)
            or review["source_sha256"]!=p["sources"][ALGORITHM.name]["sha256"]
            or review["controls_sha256"]!=p["sources"][CONTROLS.name]["sha256"]
            or review["supervisor_sha256"]!=p["sources"][Path(__file__).name]["sha256"]):
        raise RuntimeError("complete independent source/protocol review required")
    # Pin the actual interpreter used by this process, while retaining the
    # registered existing venv path used to launch the child.
    exe=Path(os.readlink("/proc/self/exe"))
    executable=exe.read_bytes()
    interpreter={"requested":sys.executable,"actual":str(exe),"bytes":len(executable),
                 "sha256":sha(executable),"version":sys.version}
    if sys.version_info[:2]!=(3,14):
        raise RuntimeError("declared existing Python 3.14 interpreter required")
    controls_dir=BASE/"wsp-cd3d-jensen-controls-v2"
    out=BASE/("wsp-cd3d-jensen-"+mode+"-v2")
    if mode=="science":
        qualified=json.loads((controls_dir/"PROCESS.json").read_bytes())
        if (qualified["status"]!="PASS_CONTROLS_ONLY" or qualified["exit_code"]!=0
                or qualified["protocol_sha256"]!=sha(protocol_raw)
                or qualified["review_sha256"]!=sha(review_raw)
                or qualified["sources"]!=pinned
                or qualified["interpreter"]!=interpreter):
            raise RuntimeError("same-source/interpreter finite controls required")
    # Exclusive directory and claim make a second execution fail before Popen.
    out.mkdir(mode=0o700,exist_ok=False)
    budget=p["budgets"][mode]
    claim={"schema":"hepta.jensen.run_once.v2","study_id":p["study_id"],"mode":mode,
           "protocol_sha256":sha(protocol_raw),"review_sha256":sha(review_raw),
           "sources":pinned,"interpreter":interpreter,"budget":budget,
           "model_forwards_authorized":0,"gradient_steps_authorized":0,
           "created_unix_ns":time.time_ns()}
    write_json(out/"RUN_ONCE_CLAIM.json",claim)
    environment=dict(os.environ)
    for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
        environment[name]="1"
    command=[sys.executable,"-I","-B",str(CONTROLS if mode=="controls" else ALGORITHM)]
    if mode=="controls":
        command+=["-v"]
    else:
        command+=[str(out)]
    def limits():
        resource.setrlimit(resource.RLIMIT_AS,(budget["address_space_bytes"],)*2)
        resource.setrlimit(resource.RLIMIT_CPU,(budget["cpu_seconds"],)*2)
        resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024*1024,)*2)
        resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    started=time.monotonic()
    timed_out=False
    term_sent=False
    kill_sent=False
    child=None
    launch_error=None
    with (out/"stdout.txt").open("xb") as stdout,(out/"stderr.txt").open("xb") as stderr:
        try:
            child=subprocess.Popen(command,cwd=str(out),env=environment,
                stdout=stdout,stderr=stderr,stdin=subprocess.DEVNULL,
                preexec_fn=limits,start_new_session=True)
            write_json(out/"LAUNCH.json",{"pid":child.pid,"argv":command,
                "created_unix_ns":time.time_ns(),"process_group":child.pid})
            try:
                child.wait(timeout=budget["external_wall_seconds"])
            except subprocess.TimeoutExpired:
                timed_out=True
                os.killpg(child.pid,signal.SIGTERM); term_sent=True
                try:
                    child.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid,signal.SIGKILL); kill_sent=True
                    child.wait(timeout=3)
        except BaseException as exc:
            launch_error=repr(exc)
            if child is not None and child.poll() is None:
                os.killpg(child.pid,signal.SIGKILL); kill_sent=True
                child.wait(timeout=3)
    elapsed=time.monotonic()-started
    stdout=(out/"stdout.txt").read_bytes()
    stderr=(out/"stderr.txt").read_bytes()
    result=None
    if mode=="science" and (out/"RESULT.json").is_file():
        raw=(out/"RESULT.json").read_bytes()
        if len(raw)<=1048576:
            data=json.loads(raw)
            result={"bytes":len(raw),"sha256":sha(raw),"status":data.get("status"),
                    "child_wall_seconds":data.get("wall_seconds"),"counts":data.get("counts")}
    exit_code=None if child is None else child.returncode
    pass_gate=(launch_error is None and child is not None and exit_code==0
        and not timed_out and elapsed<=budget["external_wall_seconds"]
        and len(stdout)<=1048576 and len(stderr)<=1048576)
    if mode=="controls":
        pass_gate=pass_gate and b"Ran 10 tests" in stderr and stderr.rstrip().endswith(b"OK")
        status="PASS_CONTROLS_ONLY" if pass_gate else "FAIL_OR_UNKNOWN_CONTROLS"
    else:
        pass_gate=(pass_gate and result is not None
            and result["status"]=="PASS_FINITE_IDEAL_LOGIT_NECESSARY_BOUNDS"
            and result["child_wall_seconds"]<=60)
        status="PASS_FINITE_GALLERY_BOUND_AUDIT" if pass_gate else "FAIL_OR_UNKNOWN_GALLERY_AUDIT"
    receipt={**claim,"schema":"hepta.jensen.process.v2","status":status,
        "pid":None if child is None else child.pid,"exit_code":exit_code,
        "reaped":child is not None and child.returncode is not None,
        "external_wall_seconds":elapsed,"timed_out":timed_out,
        "term_sent":term_sent,"kill_sent":kill_sent,"launch_error":launch_error,
        "stdout":{"bytes":len(stdout),"sha256":sha(stdout)},
        "stderr":{"bytes":len(stderr),"sha256":sha(stderr)},"result":result,
        "automatic_retry_allowed":False}
    write_json(out/"PROCESS.json",receipt)
    print(json.dumps({"status":status,"exit_code":exit_code,"wall_seconds":elapsed,
                     "process_receipt":str(out/"PROCESS.json"),"result":result},
                    sort_keys=True))
    if not pass_gate:
        raise SystemExit(1)

if __name__=="__main__":
    main()
