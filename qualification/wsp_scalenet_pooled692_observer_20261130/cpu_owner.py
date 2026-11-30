"""One bounded manufactured CPU run; preserves the original failed receipt."""
from pathlib import Path
import hashlib,json,os,resource,signal,subprocess,sys,time,traceback
sys.dont_write_bytecode=True
os.umask(0o077)
ROOT=Path(__file__).resolve().parent
OUT=ROOT/"execution"
def raw_json(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def digest(x):return dict(bytes=len(x),sha256=hashlib.sha256(x).hexdigest())
def save(path,raw):
    with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return digest(raw)
def limited():
    resource.setrlimit(resource.RLIMIT_CPU,(30,40))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
def main():
    begun,cpu=time.monotonic(),time.process_time()
    if OUT.exists():raise ValueError("existing qualification; reconcile, never silently rerun")
    protocol_raw=(ROOT/"PROTOCOL.json").read_bytes();protocol=json.loads(protocol_raw)
    pins={}
    for name,pin in protocol["sources"].items():
        raw=(ROOT/name).read_bytes()
        if digest(raw)!=pin:raise ValueError("source identity "+name)
        if name.endswith(".py"):compile(raw,str(ROOT/name),"exec")
        pins[name]=pin
    OUT.mkdir(mode=0o700)
    save(OUT/"STARTED.json",raw_json(dict(pid=os.getpid(),protocol=digest(protocol_raw),scientific_inputs=0)))
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    result=None;failure=None;rc=None
    with (OUT/"STDOUT").open("xb") as stdout,(OUT/"STDERR").open("xb") as stderr:
        child=subprocess.Popen([sys.executable,"-B",str(ROOT/"controls.py")],cwd=ROOT,stdin=subprocess.DEVNULL,
            stdout=stdout,stderr=stderr,preexec_fn=limited,env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1",
                "OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1"})
        try:rc=child.wait(timeout=55)
        except subprocess.TimeoutExpired:
            failure="manufactured wall deadline";child.kill();rc=child.wait()
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    child_cpu=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime
    output=(OUT/"STDOUT").read_bytes();errors=(OUT/"STDERR").read_bytes()
    if rc==0:
        try:
            result=json.loads(output)
            if result.get("status")!="PASS" or len(result.get("groups",{}))!=3:raise ValueError("complete three control groups")
            result_pin=save(OUT/"CONTROL_RESULT.json",raw_json(result))
        except BaseException as e:failure=type(e).__name__+": "+str(e)
    else:failure=failure or "child exit "+str(rc)
    for name,pin in pins.items():
        if digest((ROOT/name).read_bytes())!=pin:failure="bound source mutated: "+name
    total_cpu=time.process_time()-cpu+child_cpu;wall=time.monotonic()-begun
    ok=rc==0 and failure is None and result is not None and total_cpu<=35 and wall<=60
    receipt=dict(schema="hepta.scalenet.pooled692.observer.cpu-owner.v1",status="PASS" if ok else "FAILED",
        child_exit_code=rc,error=failure,sources=pins,protocol=digest(protocol_raw),
        stdout=digest(output),stderr=digest(errors),control_result=result_pin if result is not None and (OUT/"CONTROL_RESULT.json").exists() else None,
        total_child_and_owner_CPU_seconds=total_cpu,child_CPU_seconds=child_cpu,wall_seconds=wall,
        actual_checkpoint_inputs=0,actual_dataset_inputs=0,actual_NN_calls=0,new_entropy=0,
        partial_manufactured_work_not_assumed_zero=True,automatic_retry=False)
    pin=save(OUT/"OWNER_RECEIPT.json",raw_json(receipt))
    print(json.dumps(dict(receipt=receipt,pin=pin),sort_keys=True,separators=(",",":")))
    return 0 if ok else 1
if __name__=="__main__":
    try:sys.exit(main())
    except BaseException as e:
        if isinstance(e,SystemExit):raise
        print(json.dumps(dict(status="FAILED",error=type(e).__name__,message=str(e),traceback=traceback.format_exc())),flush=True)
        sys.exit(1)
