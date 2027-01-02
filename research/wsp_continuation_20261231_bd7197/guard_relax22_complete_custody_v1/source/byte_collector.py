"""One-shot byte custody for existing Guard22 ROG artifacts; no task imports."""
import os, sys, json, stat, signal, time, resource, hashlib, io, zipfile
from pathlib import Path
KEY = "wsp-bd719729-guard22-complete-byte-custody-v1"
BASE = Path("/home/qian-qi/HeptaRuntimeTasks/wsp-guard-relax22-bd719729-v3-rog-port-r1")
OUT = Path("/home/qian-qi/HeptaRuntimeTasks/wsp-guard22-complete-byte-custody-bd719729-v1")
SUMMARY_SHA = "cbbfaa92d4dd00e319b11540e86f750a267daafbf94ae5337ecad9a49e28e4d3"
RESULT_SHA = "6673a099fd586c2a8402e1f355e07659ef6d9dbffadf471d680df317bc3e88b4"
START = time.monotonic()
def stop(signum, frame): os._exit(124 if signum == signal.SIGALRM else 152)
signal.signal(signal.SIGALRM, stop)
signal.signal(signal.SIGXCPU, stop)
signal.setitimer(signal.ITIMER_REAL, 55)
resource.setrlimit(resource.RLIMIT_CPU, (45,46))
resource.setrlimit(resource.RLIMIT_AS, (512<<20,512<<20))
resource.setrlimit(resource.RLIMIT_FSIZE, (32<<20,32<<20))
resource.setrlimit(resource.RLIMIT_CORE, (0,0))
if hasattr(os,"sched_getaffinity"):
    cpus = os.sched_getaffinity(0)
    os.sched_setaffinity(0,{min(cpus)})
if os.getpriority(os.PRIO_PROCESS,0)<15:
    os.nice(15-os.getpriority(os.PRIO_PROCESS,0))
def need(ok,msg):
    if not ok: raise RuntimeError(msg)
def clock():
    need(time.monotonic()-START<50,"BYTE_WORK_DEADLINE")
def digest(raw): return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def jb(x): return (json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
def rel(s):
    p=Path(s)
    need(type(s) is str and not p.is_absolute() and s==p.as_posix() and ".." not in p.parts and "." not in p.parts,"SAFE_RELATIVE_PATH")
    return p
def read(path,cap):
    clock(); p=Path(path)
    need(p.is_absolute() and p.resolve()==p,"NO_SYMLINK_COMPONENTS")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=cap,"BOUNDED_REGULAR_SOURCE")
        pieces=[]; total=0
        while True:
            x=os.read(fd,min(1<<20,cap+1-total))
            if not x: break
            total+=len(x);need(total<=cap,"READ_CAP");pieces.append(x)
        b=os.fstat(fd)
        need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns),"SOURCE_STABLE_DURING_READ")
        raw=b"".join(pieces);need(len(raw)==a.st_size,"READ_LENGTH")
        return raw
    finally: os.close(fd)
def syncdir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
def create(path,raw):
    need(len(raw)<=32<<20,"OUTPUT_CAP")
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view);need(n>0,"SHORT_WRITE");view=view[n:]
        os.fsync(fd)
    finally: os.close(fd)
    syncdir(p.parent)
def logical_path(name):
    p=rel(name)
    if name.startswith("run/"): return BASE/"package/actual_once"/Path(*p.parts[1:])
    if name.startswith("metadata/"): return BASE/"package/metadata_once"/Path(*p.parts[1:])
    if name.startswith("private_inputs/"): return BASE/"private_inputs"/Path(*p.parts[1:])
    if name=="control/ENTRY_SOURCE.py": return BASE/"package/source/entry.py"
    if name.startswith("control/") and p.name in ("EXECUTION_CONFIG.json","ROOT_EXTERNAL_REQUEST.json","SOURCE_FREEZE.json"):
        return BASE/"package"/p.name
    raise RuntimeError("UNEXPECTED_LOGICAL_ORIGINAL")
def main(payload):
    need(payload["schema"]=="hepta.guard22.byte-custody-input.v1" and payload["execution_id"]==KEY,"INPUT_ID")
    source=payload["collector_source"].encode()
    need(digest(source)==payload["collector_source_identity"],"COLLECTOR_SOURCE_IDENTITY")
    OUT.mkdir(mode=0o700,exist_ok=False);syncdir(OUT.parent)
    create(OUT/"COLLECTOR_SOURCE.py",source)
    create(OUT/"INPUT_ENVELOPE.private.json",jb(payload))
    create(OUT/"INTENT.json",jb({"execution_id":KEY,"scope":"Existing bytes/hash/CRC only","numeric_or_scientific_calls":0,"resource":{"work_seconds":50,"alarm_seconds":55,"outer_H_seconds":60,"CPU":[45,46],"address_space_bytes":512<<20,"CPU_affinity_count":1},"began_monotonic":START}))
    raw=read(BASE/"artifacts_once/GUARD_RELAX22_SUMMARY.private.json",1<<20)
    need(digest(raw)=={"bytes":38367,"sha256":SUMMARY_SHA},"SUMMARY_IDENTITY")
    summary=json.loads(raw)
    need(summary["original_files"]==82 and summary["original_bytes"]==19137858 and summary["fragment_count"]==135,"ORIGINAL_MANIFEST_TOTALS")
    need(summary["all_original_bytes_packaged"] is True and summary["numerical_recalculation_performed_by_packager"] is False,"ORIGINAL_PACKAGING_SCOPE")
    need(len(summary["parts"])==8 and len(summary["originals"])==82,"ORIGINAL_COUNTS")
    sources={"original_parts/GUARD_RELAX22_SUMMARY.private.json":raw}
    original_file_ids={str(BASE/"artifacts_once/GUARD_RELAX22_SUMMARY.private.json"):digest(raw)}
    zips={};expected_chunks={x["name"]:set() for x in summary["parts"]}
    for part in summary["parts"]:
        name=part["name"];rel(name)
        need(name in tuple("GuardRelax22_PART_%02d.private.zip"%i for i in range(8)),"PART_NAME")
        p=BASE/"artifacts_once"/name;data=read(p,4<<20)
        need(digest(data)=={"bytes":part["bytes"],"sha256":part["sha256"]},"PART_IDENTITY")
        original_file_ids[str(p)]=digest(data);sources["original_parts/"+name]=data
        z=zipfile.ZipFile(io.BytesIO(data),"r")
        infos=z.infolist();names=[x.filename for x in infos]
        need(len(infos)==part["fragments"] and len(set(names))==len(names),"UNIQUE_FRAGMENT_COUNT")
        need(all(x.compress_type==zipfile.ZIP_STORED and not x.is_dir() for x in infos),"ORIGINAL_PART_STORED")
        need(z.testzip() is None,"PART_CRC")
        zips[name]=z
    checked={};fragments=0
    for name,description in sorted(summary["originals"].items()):
        clock();rel(name)
        h=hashlib.sha256();pos=0
        for chunk in description["chunks"]:
            need(chunk["offset"]==pos and chunk["part"] in zips,"CONTIGUOUS_FRAGMENT")
            need(chunk["member"] not in expected_chunks[chunk["part"]],"NO_DUPLICATE_FRAGMENT")
            data=zips[chunk["part"]].read(chunk["member"])
            need(digest(data)=={"bytes":chunk["bytes"],"sha256":chunk["sha256"]},"FRAGMENT_IDENTITY")
            h.update(data);pos+=len(data);fragments+=1
            expected_chunks[chunk["part"]].add(chunk["member"])
        expected={"bytes":description["bytes"],"sha256":description["sha256"]}
        need({"bytes":pos,"sha256":h.hexdigest()}==expected,"RECONSTRUCTED_ORIGINAL_IDENTITY")
        p=logical_path(name);current=read(p,16<<20)
        need(digest(current)==expected,"CURRENT_ORIGINAL_EQUALS_ARCHIVE")
        original_file_ids[str(p)]=expected
        checked[name]=expected
    need(fragments==135 and sum(x["bytes"] for x in checked.values())==19137858,"RECONSTRUCTION_TOTALS")
    need(checked["run/science/RESULT.private.json"]=={"bytes":53742,"sha256":RESULT_SHA},"RESULT_ORIGINAL_IDENTITY")
    for name,z in zips.items():
        need(set(z.namelist())==expected_chunks[name],"NO_UNREFERENCED_FRAGMENTS")
        z.close()
    for item in payload["extra_originals"]:
        name=item["relative"];rel(name)
        need(name in ("ROOT_SCIENCE_DISPATCH.json","BYTE_STAGE.json","ROOT_PREPARATION_PAYLOAD.json"),"EXTRA_ALLOWLIST")
        p=BASE/name;data=read(p,1<<20)
        need(digest(data)=={"bytes":item["bytes"],"sha256":item["sha256"]},"EXTRA_IDENTITY")
        sources["root_receipts/"+name]=data;original_file_ids[str(p)]=digest(data)
    # These are exact returned tool text fields and exact stdout/stderr bytes,
    # plus their surrounding response objects serialized by this caller.
    for name,text in payload["text_receipts"].items():
        rel(name);need(type(text) is str and len(text.encode())<=1<<20,"BOUNDED_RECEIPT")
        sources["external/"+name]=text.encode()
    stdout=bytes.fromhex(payload["stdout_hex"]);stderr=bytes.fromhex(payload["stderr_hex"])
    need(len(stdout)==1750 and len(stderr)==0,"COMPLETE_SCIENCE_STDIO")
    sources["external/SCIENTIFIC_STDOUT.txt"]=stdout;sources["external/SCIENTIFIC_STDERR.txt"]=stderr
    sources["custody/COLLECTOR_SOURCE.py"]=source
    sources["custody/INTENT.json"]=read(OUT/"INTENT.json",1<<20)
    for p,expected in sorted(original_file_ids.items()):
        need(digest(read(p,16<<20))==expected,"ALL_CURRENT_ORIGINALS_UNCHANGED_AFTER")
    report={"schema":"hepta.guard22.complete-byte-custody.v1","execution_id":KEY,
       "original_science_execution_id":summary["execution_id"],"original_job_id":"1a2d5380fe6-2493-56d",
       "original_files_verified":82,"original_bytes_verified":19137858,
       "parts_verified":8,"fragments_crc_hash_verified":135,"all_originals_current_file_hash_equal":True,
       "all_original_source_files_unchanged_after":True,"original_identities":checked,
       "all_read_file_identities":original_file_ids,
       "scope":"bytes/hash/CRC and packaging metadata only; no scientific numerical recalculation",
       "no_target_import":True,"new_science_calls":0,"original_process_status_is_external_evidence":True,
       "extra_receipt_origin":"Exact tool text fields and caller JSON serialization of full responses; not transport wire bytes",
       "elapsed_before_zip":time.monotonic()-START}
    report_raw=jb(report);create(OUT/"CUSTODY_REPORT.private.json",report_raw)
    sources["custody/CUSTODY_REPORT.private.json"]=report_raw
    manifest={"schema":"hepta.guard22.complete-custody-members.v1","execution_id":KEY,
              "members":{k:digest(v) for k,v in sorted(sources.items())},"self_excluded":True}
    sources["MANIFEST.private.json"]=jb(manifest)
    need(sum(map(len,sources.values()))<=24<<20 and len(sources)<=32,"COMPLETE_PACKAGE_BOUNDS")
    zp=OUT/"Guard22_ROG_Actual_Complete.private.zip"
    fd=os.open(zp,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as f:
        with zipfile.ZipFile(f,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
            for name,data in sorted(sources.items()):
                clock();zi=zipfile.ZipInfo(name,(1980,1,1,0,0,0));zi.create_system=3
                zi.external_attr=(stat.S_IFREG|0o600)<<16;zi.compress_type=zipfile.ZIP_DEFLATED
                archive.writestr(zi,data,compresslevel=6)
        f.flush();os.fsync(f.fileno())
    syncdir(OUT)
    data=read(zp,24<<20)
    with zipfile.ZipFile(io.BytesIO(data),"r") as archive:
        need(set(archive.namelist())==set(sources) and len(archive.infolist())==len(sources),"FINAL_MEMBER_SET")
        for name,original in sources.items():
            need(archive.read(name)==original,"FINAL_FULL_BYTE_READBACK")
    result={"schema":"hepta.guard22.complete-custody-result.v1","execution_id":KEY,
       "status":"COMPLETE","archive":{"path":str(zp),**digest(data),"members":len(sources)},
       "original_files_verified":82,"original_bytes_verified":19137858,"parts_verified":8,
       "fragment_count":135,"source_files_after_equal":True,"new_science_calls":0,
       "elapsed_after_archive_fsync":time.monotonic()-START}
    clock();create(OUT/"RESULT.private.json",jb(result));syncdir(OUT)
    print(json.dumps(result,sort_keys=True),flush=True)
    return 0
payload=None
try:
    raw=sys.stdin.buffer.read((1<<20)+1);need(len(raw)<=1<<20,"INPUT_ONE_MIB")
    payload=json.loads(raw);rc=main(payload)
except Exception as exc:
    if OUT.is_dir():
        try: create(OUT/"FAILURE.private.json",jb({"execution_id":KEY,"type":type(exc).__name__,"message":str(exc),"new_science_calls":0,"original_files_never_written":True,"elapsed":time.monotonic()-START}))
        except Exception: pass
    print(json.dumps({"execution_id":KEY,"status":"FAILED","type":type(exc).__name__,"message":str(exc),"new_science_calls":0}),flush=True);rc=1
sys.exit(rc)
