"""One owned local CPU launch, with an external 600-second wall limit."""
from pathlib import Path
import argparse,datetime,hashlib,json,os,signal,subprocess,sys,time,resource
ROOT=Path(__file__).resolve().parents[1]
def save(path,value):
    with path.open("x") as f:json.dump(value,f,sort_keys=True,indent=2);f.write("\n");f.flush();os.fsync(f.fileno())
    fd=os.open(path.parent,os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--expected-protocol-sha256",required=True);args=parser.parse_args()
    b=(ROOT/"PROTOCOL_FROZEN.json").read_bytes();h=hashlib.sha256(b).hexdigest()
    if h!=args.expected_protocol_sha256:raise ValueError("frozen protocol pin")
    p=json.loads(b)
    if str(ROOT)!=p["fixed_root"]:raise ValueError("resolved original working root")
    for rel,pin in p["source_pins"].items():
        if hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()!=pin:raise ValueError("source pin: "+rel)
    cmd=[sys.executable,str(ROOT/"source/run_fresh128.py"),"--output",str(ROOT/"run"),"--expected-protocol-sha256",h]
    start=time.monotonic();ru0=resource.getrusage(resource.RUSAGE_CHILDREN);pid=None;timed_out=False;exit_code=None
    save(ROOT/"LAUNCH_INTENT.private.json",{"request_id":p["request_id"],"protocol_sha256":h,
        "created_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"supervisor_pid":os.getpid(),
        "argv":cmd,"hard_wall_seconds":p["limits"]["external_wall_seconds"],
        "single_launch":True,"existing_intent_never_retried":True,
        "cross_host_scope":"Original task/controller must reconcile unknown executions before any copy or launch."})
    with (ROOT/"science.stdout.private.log").open("xb") as out,(ROOT/"science.stderr.private.log").open("xb") as err:
        child=subprocess.Popen(cmd,stdout=out,stderr=err,start_new_session=True);pid=child.pid
        while child.poll() is None:
            if time.monotonic()-start>p["limits"]["external_wall_seconds"]:
                timed_out=True;os.killpg(child.pid,signal.SIGTERM)
                try:child.wait(timeout=3)
                except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait()
                break
            time.sleep(.25)
        exit_code=child.returncode
    ru1=resource.getrusage(resource.RUSAGE_CHILDREN)
    record={"schema":"fresh128-local-execution-receipt-v1","request_id":p["request_id"],"protocol_sha256":h,
        "finished_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"child_pid":pid,
        "exit_code":exit_code,"external_wall_timeout":timed_out,"wall_seconds":time.monotonic()-start,
        "waited_child_cpu_seconds":(ru1.ru_utime+ru1.ru_stime)-(ru0.ru_utime+ru0.ru_stime),
        "source_pins":p["source_pins"],"no_retry":True,"all_existing_partial_files_retained":True,
        "science_cooperative_limit_seconds":p["limits"]["science_wall_seconds"],
        "hard_limit_seconds":p["limits"]["external_wall_seconds"],
        "scope":"Local CPU fallback after a current successful separate cloud reproduction and verified private-input transport limits; this scientific panel does not claim Colab execution."}
    save(ROOT/"EXECUTION_RECEIPT.json",record);print(json.dumps(record),flush=True)
    raise SystemExit(exit_code if exit_code is not None and exit_code>=0 else 1)
if __name__=="__main__":main()

