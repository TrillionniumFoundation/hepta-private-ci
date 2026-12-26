#!/usr/bin/env python3
"""One old33 complete319 aggregate-rank entry. UNBOUND is deliberately unrunnable."""
import copy,ctypes,decimal,errno,fractions,gzip,hashlib,io,json,linecache,math,os,resource,stat,struct,sys,time,tokenize,traceback,types,zipfile,zlib
from collections import defaultdict
from pathlib import Path,PurePosixPath
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
PROTOCOL_SHA256="4fbe1afe43bd0fa8c8d62211773b483c3690393e61491a1e11a66c397a6fcb1d"
KEY="wsp601614-old33q56-inner-local-20261221-v1"
ORDER=("runtime_guard","value_io","exact_words","rank_checkpoint_probes","bind_old33_inputs",
       "catalog_safe_binding","aggregate_rank_interval","native_rank_head",
       "interval_query_runner","old33_interval_worker","evidence_packets")
def need(v,m):
    if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def pinread(pin):
    p=Path(pin["path"]);need(p.is_absolute() and not p.is_symlink(),"absolute original pin path")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        s=os.fstat(f.fileno());need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size==pin["bytes"],"one regular exact pinned file")
        raw=f.read(s.st_size+1);t=os.fstat(f.fileno())
    need(all(getattr(s,k)==getattr(t,k) for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")),"stable full pin read")
    need(len(raw)==pin["bytes"] and sha(raw)==pin["sha256"],"whole pinned bytes")
    return raw
def create(path,value):
    raw=(json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()
    need(len(raw)<=4194304,"entry artifact bound")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view);need(n>0,"positive entry write");view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    need(Path(path).read_bytes()==raw,"complete entry readback")
    return {"path":str(path),"bytes":len(raw),"sha256":sha(raw)}
def load_real(name,pin):
    need(name not in sys.modules,"fresh fixed module namespace "+name)
    raw=pinread(pin);path=Path(pin["path"])
    need(path.suffix==".py" and path.name==name+".py","real source origin name")
    module=types.ModuleType(name);module.__file__=str(path);module.__package__="";module.__loader__=None
    sys.modules[name]=module
    try:exec(compile(raw,str(path),"exec",dont_inherit=True),module.__dict__)
    except BaseException:
        sys.modules.pop(name,None);raise
    return module
def verify_manifest(root):
    root=Path(root);mp=root/"OUTPUT_MANIFEST.json"
    raw=mp.read_bytes()
    need(len(raw)<=4194304,"bounded actual worker manifest")
    manifest=json.loads(raw);files=manifest["files"]
    need(not manifest.get("partial_streams") and not manifest.get("errors_present")
         and manifest.get("all_complete_records_closed") is True,"closed successful scientific manifest")
    names=[x["path"] for x in files]
    need(len(names)==len(set(names)) and len(names)<=512 and "RESULT.json" in names,"unique bounded scientific namespace")
    total=0
    for row in files:
        rel=PurePosixPath(row["path"])
        need(not rel.is_absolute() and ".." not in rel.parts and "\\" not in row["path"],"relative scientific member")
        pinread({"path":str(root/row["path"]),"bytes":row["bytes"],"sha256":row["sha256"]})
        total+=row["bytes"]
    need(total==manifest["total_tracked_bytes"]<=25*1024*1024,"complete scientific byte account")
    paths=list(root.rglob("*"));need(not any(p.is_symlink() for p in paths),"no linked scientific artifact")
    actual=sorted(str(p.relative_to(root)) for p in paths if p.is_file())
    need(actual==sorted(names+["OUTPUT_MANIFEST.json"]),"complete scientific output namespace")
    return {"path":str(mp),"bytes":len(raw),"sha256":sha(raw),"files":len(files),"all_members_whole_byte_verified":True,"raw_bytes_excluding_manifest":total}
def failure(stage,error):
    return {"stage":stage,"type":type(error).__name__,"message":str(error)[:3000],
            "traceback":traceback.format_exc()[-12000:]}
def main():
    cpu0=time.process_time();wall0=time.monotonic()
    need(len(PROTOCOL_SHA256)==64 and all(c in "0123456789abcdef" for c in PROTOCOL_SHA256),
         "source-only entry is not frozen")
    pp=HERE/"PROTOCOL_FROZEN.json";raw=pp.read_bytes()
    need(sha(raw)==PROTOCOL_SHA256,"frozen full protocol")
    protocol=json.loads(raw)
    need(protocol["scientific_key"]==KEY and
         Path(protocol["scientific_output_root"])==Path.cwd()/"scientific",
         "exact unique problem and current work output")
    need(set(protocol["source_pins"])==set(ORDER),"complete fixed source namespace")
    pin={"path":str(pp),"bytes":len(raw),"sha256":PROTOCOL_SHA256}
    result=None;worker_exit=None;verified=None;packet_report=None;denied=[];errors=[]
    modules={};loaded=[];guard_record=None;ok=False;identity_after=False
    try:
        guard=load_real("runtime_guard",protocol["source_pins"]["runtime_guard"])
        loaded.append("runtime_guard");guard.limits()
        profile=guard.RuntimeProfile(protocol["runtime_pins"])
        guard_record,denied=guard.install(protocol["runtime_pins"])
        create(Path.cwd()/"ENTRY_BEFORE.json",{
            "scientific_key":KEY,"protocol":pin,"actual_process_pid":os.getpid(),
            "runtime_guard":guard_record,"scientific_calls_at_this_point":0,
            "numeric_profile_gate_is_first_worker_step_before_model_or_world_consumption":True,
            "entry_is_independent_watchdog":False})
        for name in ORDER[1:]:
            modules[name]=load_real(name,protocol["source_pins"][name]);loaded.append(name)
        worker_exit,result=modules["old33_interval_worker"].run(
            protocol,PROTOCOL_SHA256,profile,guard_record,denied)
        verified=verify_manifest(protocol["scientific_output_root"])
    except BaseException as error:errors.append(failure("worker_or_manifest",error))
    finally:
        try:
            for original in protocol["source_pins"].values():pinread(original)
            for original in protocol["inputs"].values():pinread(original)
            for original in protocol["runtime_pins"].values():pinread(original)
            need(sha(pp.read_bytes())==PROTOCOL_SHA256,"protocol unchanged after")
            identity_after=True
        except BaseException as error:errors.append(failure("ending_complete_identity",error))
        try:
            packer=modules.get("evidence_packets")
            if packer is None:
                packer=load_real("evidence_packets",protocol["source_pins"]["evidence_packets"])
                loaded.append("evidence_packets")
            packet_report=packer.package_raw(protocol["scientific_output_root"],
                                             Path.cwd()/"artifacts",KEY)
        except BaseException as error:errors.append(failure("complete_raw_packet_retention",error))
    ok=bool(worker_exit==0 and result and result.get("scientific_completed") is True
            and result.get("finalization_complete") is True and not result.get("errors")
            and not result.get("denied_events") and not result.get("partial_streams")
            and verified and verified["all_members_whole_byte_verified"]
            and packet_report and packet_report["byte_retention_complete"]
            and identity_after and not denied and not errors)
    code=0 if ok else 2
    create(Path.cwd()/"ENTRY_RESULT.json",{
        "scientific_key":KEY,"entry_exit_code":code,"scientific_completed":ok,
        "finalization_complete":ok,"worker_returned_exit_code":worker_exit,
        "scientific_status":None if result is None else result.get("status"),
        "scientific_manifest":verified,"packet_retention":packet_report,
        "all_input_source_runtime_bytes_unchanged_after":identity_after,
        "pinned_real_origin_modules_loaded":loaded,"errors":errors,
        "runtime_denials_observed":list(denied),
        "entry_process_cpu_snapshot_seconds":time.process_time(),
        "entry_process_cpu_increment_seconds":time.process_time()-cpu0,
        "entry_wall_seconds":time.monotonic()-wall0,
        "entry_is_independent_watchdog":False,"provider_attestation":False,
        "actual_independent_parent_or_normal_provider_terminal_required":True,
        "hard_kill_can_prevent_this_finally_and_receipt":True,
        "hard_kill_prefix_must_be_retained_by_independent_parent":True})
    return code
if __name__=="__main__":raise SystemExit(main())
