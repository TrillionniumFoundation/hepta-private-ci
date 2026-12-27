#!/usr/bin/env python3
"""One frozen saved-value diagnostic entry; not an independent watchdog."""
import hashlib,json,os,sys,time,traceback
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
PROTOCOL_SHA256="1ee3794a108a62543bc9482c49f8948508c53970c7a8b7e26f51aa676dccf3bb"
KEY="wsp601614-fixed177-saved-negative-witness-20261220-v1"
def create(path,value):
    raw=(json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()
    if len(raw)>4194304:raise ValueError("bounded entry output")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view)
            if n<=0:raise OSError("nonpositive write")
            view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    if Path(path).read_bytes()!=raw:raise ValueError("entry readback")
def main():
    wall0=time.monotonic();cpu0=time.process_time();result=None;denied=[];guard=None
    if len(PROTOCOL_SHA256)!=64:raise ValueError("not frozen")
    p=HERE/"PROTOCOL_FROZEN.json";raw=p.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PROTOCOL_SHA256:raise ValueError("frozen protocol")
    protocol=json.loads(raw)
    if protocol["scientific_key"]!=KEY:raise ValueError("same independent key")
    pp={"path":str(p),"bytes":len(raw),"sha256":PROTOCOL_SHA256}
    for pin in protocol["source_pins"].values():
        path=Path(pin["path"]);b=path.read_bytes()
        if path.is_symlink() or len(b)!=pin["bytes"] or hashlib.sha256(b).hexdigest()!=pin["sha256"]:raise ValueError("whole source pin")
    sys.path.insert(0,str(HERE/"source"))
    from causal_guard import limits,install
    before=limits()
    try:
        guard,denied=install()
        create(Path.cwd()/"ENTRY_BEFORE.json",{"scientific_key":KEY,"protocol":pp,"actual_process_pid":os.getpid(),
            "limits":before,"runtime_guard":guard,"new_scientific_calls":0,"entry_is_independent_watchdog":False})
        from causal_saved177 import run
        result=run(protocol,pp,guard,denied)
        code=0 if result.get("scientific_completed") is True else 2;error=None
    except BaseException as exc:
        code=2;error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    create(Path.cwd()/"ENTRY_RESULT.json",{"scientific_key":KEY,"entry_exit_code":code,
        "scientific_completed":bool(result and result.get("scientific_completed")),
        "scientific_status":None if result is None else result.get("status"),"error":error,
        "runtime_denials_observed":list(denied),"entry_process_cpu_snapshot_seconds":time.process_time(),
        "entry_process_cpu_increment_seconds":time.process_time()-cpu0,"entry_wall_seconds":time.monotonic()-wall0,
        "actual_parent_wait4_receipt_required":True,"not_provider_resource_attestation":True})
    return code
if __name__=="__main__":raise SystemExit(main())
