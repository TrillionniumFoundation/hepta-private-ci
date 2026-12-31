"""Compile the frozen full-Z0 qualifier once; never execute its binary."""
from pathlib import Path, PurePosixPath
import hashlib, json, os, resource, signal, subprocess, time, traceback, zipfile
ROOT = Path(__file__).resolve().parent
PACKET_PIN = {"bytes":232927,"sha256":"56eff6ed9f90bb5afb0ac5e30fc402125f4087c111c00d929d6eef7ffd82cb64"}
COMPILER = Path("/home/qian-qi/.rustup/toolchains/stable-x86_64-unknown-linux-gnu/bin/rustc")
COMPILER_PIN = {"bytes":647568,"sha256":"5073422953727c9427a76b7fce03aa9404da46315e5a1e4965389512a41e8db0"}
INPUT = Path("/home/qian-qi/ndu_r372_body_endpoint_poll_282018_v1/body_endpoint_poll_v1_inputs.private.zip")
INPUT_PIN = {"bytes":1377556,"sha256":"ac8fd114143a1ebcfdda6eb1b2466c7bda8b0c878143fcb45b6b8172d96009e1"}
SELECTED = {"inputs/BASE_AFTER.hcsnq":{"bytes":1526,"sha256":"1f87cab3767633a8507537cd05d489c1585b2b9bdfded8023daf748b2ee6fc42"},
 "inputs/FIXED_INPUTS.bin":{"bytes":14112,"sha256":"25d780570c0b6ddf772a8341b6fec57b8953a03856bf6c26d6f122b774431268"}}
os.umask(0o077)
def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def read(path, cap=4*1024**2):
    if path.is_symlink() or not path.is_file(): raise ValueError("regular file "+str(path))
    with path.open("rb") as f: raw=f.read(cap+1)
    if len(raw)>cap: raise ValueError("file cap "+str(path))
    return raw
def write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        if f.write(raw)!=len(raw): raise OSError("short write")
        f.flush(); os.fsync(f.fileno())
    if read(path)!=raw: raise OSError("full readback")
def need(ok, message):
    if not ok: raise ValueError(message)
def error(stage):
    return {"stage":stage,"traceback":traceback.format_exc()}
def child_limits():
    resource.setrlimit(resource.RLIMIT_CPU,(160,170))
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16*1024**2,16*1024**2))
    resource.setrlimit(resource.RLIMIT_NOFILE,(128,128))
    os.sched_setaffinity(0,set(sorted(os.sched_getaffinity(0))[:2]))
    os.nice(10)
def main():
    rec={"schema":"ndu-qvi-full-z0-build-v1","candidate_executions":0,"model_forward_calls":0,
         "compiler_calls":0,"errors":[],"source_before":{},"source_after":{},
         "binary_pin":None,"compiler_returncode":None,"automatic_retry":False,
         "aggregate_memory_enforcement_observed":False}
    source=ROOT/"sealed"; binary=ROOT/"qvi_full_z0_qualify"
    child=None; handles=[]; start=time.monotonic_ns()
    try:
        packet_raw=read(ROOT/"SOURCE_PACKET.json")
        need(pin(packet_raw)==PACKET_PIN,"source packet identity")
        packet=json.loads(packet_raw)
        need(len(packet["members"])==29,"fixed source members")
        for row in packet["members"]:
            p=PurePosixPath(row["path"])
            need(not p.is_absolute() and ".." not in p.parts,"relative member")
            raw=row["text"].encode()
            need(pin(raw)=={k:row[k] for k in ("bytes","sha256")},"source member identity")
            write(source/row["path"],raw)
            rec["source_before"][row["path"]]=pin(read(source/row["path"]))
        rec["compiler_before"]=pin(read(COMPILER))
        need(rec["compiler_before"]==COMPILER_PIN,"compiler identity")
        need(pin(read(INPUT))==INPUT_PIN,"original input archive identity")
        with zipfile.ZipFile(INPUT) as z:
            for name,expected in SELECTED.items():
                raw=z.read(name); need(pin(raw)==expected,"private input member")
                write(ROOT/name,raw)
        rec["input_before"]={name:pin(read(ROOT/name)) for name in SELECTED}
        command=[str(COMPILER),"--edition=2024","-C","opt-level=2","-C","debuginfo=0",
            "-C","codegen-units=1","-C","target-feature=+crt-static","-C","strip=symbols",
            str(source/"qualification/qvi_full_z0_qualify_v1.rs"),"-o",str(binary)]
        rec["argv"]=command
        write(ROOT/"BUILD_PRE_EXECUTION.json",(json.dumps(rec,sort_keys=True,indent=2)+"\n").encode())
        out=(ROOT/"BUILD.stdout").open("xb"); handles.append(out)
        err=(ROOT/"BUILD.stderr").open("xb"); handles.append(err)
        rec["compiler_calls"]=1
        child=subprocess.Popen(command,cwd=ROOT,stdout=out,stderr=err,
            start_new_session=True,preexec_fn=child_limits)
        rec["compiler_pid"]=child.pid
        rec["compiler_returncode"]=child.wait(timeout=180)
    except BaseException:
        rec["errors"].append(error("prepare_or_compile"))
    finally:
        if child is not None:
            try:
                if child.poll() is None: os.killpg(child.pid,signal.SIGKILL)
                rec["compiler_returncode"]=child.wait(timeout=15)
                rec["compiler_reaped"]=True
            except BaseException: rec["errors"].append(error("compiler_cleanup"))
        for f in handles:
            try: f.close()
            except BaseException: rec["errors"].append(error("log_close"))
        rec["compile_owner_wall_ns"]=time.monotonic_ns()-start
        try:
            for name,expected in rec["source_before"].items():
                actual=pin(read(source/name)); rec["source_after"][name]=actual
                need(actual==expected,"changed source "+name)
            need(len(rec["source_after"])==29,"complete source after")
            rec["compiler_after"]=pin(read(COMPILER))
            need(rec["compiler_after"]==COMPILER_PIN,"changed compiler")
            rec["input_after"]={name:pin(read(ROOT/name)) for name in SELECTED}
            need(rec["input_after"]==SELECTED,"changed private input")
            need(pin(read(INPUT))==INPUT_PIN,"changed parent archive")
            need(pin(read(ROOT/"SOURCE_PACKET.json"))==PACKET_PIN,"changed source packet")
        except BaseException: rec["errors"].append(error("post_identity"))
    if rec["compiler_returncode"]==0 and not rec["errors"]:
        try:
            rec["binary_pin"]=pin(read(binary))
            metadata=subprocess.run(["/usr/bin/readelf","-h","-l","-d",str(binary)],
                capture_output=True,text=True,timeout=20)
            rec["readelf"]={"returncode":metadata.returncode,"stdout":metadata.stdout,"stderr":metadata.stderr}
            need(metadata.returncode==0,"readelf failure")
            need("INTERP" not in metadata.stdout and "(NEEDED)" not in metadata.stdout,"static executable")
            need(rec["binary_pin"]["bytes"]<=4*1024**2,"binary exceeds private file cap")
            rec["statically_linked_no_interpreter"]=True
        except BaseException: rec["errors"].append(error("binary_metadata"))
    for name in ("BUILD.stdout","BUILD.stderr"):
        try: rec[name]=pin(read(ROOT/name,65536))
        except BaseException: rec["errors"].append(error(name))
    rec["passed"]=bool(rec["compiler_returncode"]==0 and not rec["errors"] and rec["binary_pin"])
    raw=(json.dumps(rec,sort_keys=True,indent=2)+"\n").encode()
    write(ROOT/"BUILD_RECEIPT.json",raw)
    print(json.dumps({"passed":rec["passed"],"receipt":pin(raw),"binary":rec["binary_pin"],
        "compiler_calls":rec["compiler_calls"],"candidate_executions":0,"errors":rec["errors"]}),flush=True)
    return 0 if rec["passed"] else 1
if __name__=="__main__": raise SystemExit(main())
