#!/usr/bin/env python3
"""One bounded saved-data exact PAIR analysis entry. No dependency install or second child."""
import hashlib,json,os,stat,sys,time,traceback
from pathlib import Path
PROTOCOL=Path("/home/qq/.local/share/hepta-research/wsp601614-value177-20261220/three_state_exact_readout_preparation_v1/PROTOCOL_FROZEN.json")
PROTOCOL_BYTES=7299
PROTOCOL_SHA="0ca92308a254f27361d5fb86978f7462d30b0076ba27477d6aa3917aad10cb34"
KEY="wsp601614-three-state-exact-readout-20261220-v1"
def need(v,m):
    if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def checked(p,size,digest):
    p=Path(p);need(p.is_absolute() and not p.is_symlink(),"absolute regular source")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        s=os.fstat(f.fileno());need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size==size,"exact regular source")
        b=f.read(size+1);t=os.fstat(f.fileno())
    need(all(getattr(s,k)==getattr(t,k) for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")),"stable source read")
    need(len(b)==size and sha(b)==digest,"complete frozen source bytes")
    return b
def save(name,value):
    b=(json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()
    need(len(b)<=262144,"bounded entry receipt")
    fd=os.open(Path.cwd()/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        v=memoryview(b)
        while v:
            n=os.write(fd,v);need(n>0,"positive write");v=v[n:]
        os.fsync(fd)
    finally:os.close(fd)
    need((Path.cwd()/name).read_bytes()==b,"entry receipt readback")
    return {"path":str(Path.cwd()/name),"bytes":len(b),"sha256":sha(b)}
def main():
    start=time.monotonic()
    report={"schema":"wsp.three-state-exact-readout.entry-result.v1","scientific_key":KEY,
            "scientific_worker_called":False,"scientific_completed":False,
            "exact_minimum_verified":False,"provider_attestation":False,
            "is_independent_watchdog":False,"error":None}
    try:
        need(len(sys.argv)==1,"no adaptive numerical arguments")
        need("numpy" not in sys.modules and sys.flags.isolated and sys.dont_write_bytecode,
             "isolated entry before numerical import")
        raw=checked(PROTOCOL,PROTOCOL_BYTES,PROTOCOL_SHA);protocol=json.loads(raw)
        need(protocol["scientific_key"]==KEY,"frozen scientific key")
        need(Path.cwd()/ "scientific"==Path(protocol["scientific_output_root"]),"fixed actual work path")
        source_root=PROTOCOL.parent/"source"
        need(set(protocol["source_pins"])=={"analyse_three.py","exact_three.py","exact_guard.py","value_io.py"},
             "complete source closure")
        for name,pin in protocol["source_pins"].items():
            need(Path(pin["path"])==source_root/name,"bound local source path")
            checked(pin["path"],pin["bytes"],pin["sha256"])
        pin=protocol["method_pin"];checked(pin["path"],pin["bytes"],pin["sha256"])
        save("ENTRY_BEFORE.json",{"scientific_key":KEY,"protocol_sha256":PROTOCOL_SHA,
             "source_bytes_checked":True,"scientific_worker_not_yet_called":True})
        sys.path.insert(0,str(source_root))
        from analyse_three import run
        report["scientific_worker_called"]=True
        result=run(protocol)
        report["scientific_completed"]=bool(result.get("scientific_completed") is True
            and result.get("finalization_complete") is True and not result.get("errors") and not result.get("denied_events"))
        report["exact_minimum_verified"]=bool(report["scientific_completed"] and result.get("exact_three_PAIR_minimum_verified") is True)
        report["scientific_status"]=result.get("status")
        rp=Path(protocol["scientific_output_root"])/"RESULT.json"
        b=rp.read_bytes();report["scientific_result"]={"path":str(rp),"bytes":len(b),"sha256":sha(b)}
    except BaseException as error:
        report["error"]={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
    report["entry_wall_seconds"]=time.monotonic()-start
    report["entry_process_cpu_total_seconds"]=time.process_time()
    pin=save("ENTRY_RESULT.json",report)
    print(json.dumps({"entry_result":pin,"scientific_completed":report["scientific_completed"],
                      "exact_minimum_verified":report["exact_minimum_verified"]}),flush=True)
    return 0 if report["scientific_completed"] and report["error"] is None else 2
if __name__=="__main__":raise SystemExit(main())

