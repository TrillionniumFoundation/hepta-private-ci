"""Independent read-only validation of completed resolver controls; no candidate imports."""
import hashlib,json,os,stat,sys,time,traceback,zipfile,resource
from pathlib import Path,PurePosixPath
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-recovery-20261226-v2/resolve_v2")
OUT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-recovery-20261226-v2/resolve_readback_v2")
PINS=json.loads("{\"RESULT.json\":{\"bytes\":775,\"sha256\":\"33bf7d2ad8cdd1429926bb1754787f37ab4c96fdb90208665b9bbacfdfa8034a\"},\"PROCESS.json\":{\"bytes\":306,\"sha256\":\"16fa10d5ffaa77334fb263da15e7e72fc1c9543227c03d894d568886055c44bd\"},\"ADMISSION.json\":{\"bytes\":834,\"sha256\":\"b064e320f67c9bad764a4b06bad91a1dbdf4c2141db1c23ac92f19dd19ca6235\"},\"JOURNAL.jsonl\":{\"bytes\":21063,\"sha256\":\"7d239b394890133dfab25089e99835e2dcb1e78ef79b4ffb81a50fbf4b72d815\"},\"RECEIPT.json\":{\"bytes\":373,\"sha256\":\"6b21d1bc774b8b2e3d160d46d19b22f20da77646adc0ef0668e292f12c5b3460\"},\"CONTROL_MANIFEST.json\":{\"bytes\":7785,\"sha256\":\"a16148e033176626ddb32d237ec7f2867477296be95487867bcb3e1a3be51eb3\"},\"RESOLVED_WHEELS.json\":{\"bytes\":43919,\"sha256\":\"5ed3824e226a1954e533edab18c82fdc06fe04a2661ce5469891240a066c6e78\"}}")
COMMIT="50431a12b13397c2ac3463328905f5511f5b0372"
MF="63de0f4eff3b2ae184ba6686589851ece1df76c6af74d3aa845b4e28755320e2"
JOB="1a2b2c7d728-d253-30364"
START=time.monotonic()
def sha(b):return hashlib.sha256(b).hexdigest()
def check():
    if time.monotonic()-START>30:raise TimeoutError("readonly validation deadline")
def raw(path,cap=16777216):
    check()
    if path.is_symlink() or any(p.is_symlink() for p in path.parents):raise ValueError("nonsymlink original")
    with path.open("rb") as f:
        a=os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or not 0<=a.st_size<=cap:raise ValueError("bounded original")
        b=f.read(a.st_size+1);z=os.fstat(f.fileno())
    stamp=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    if stamp(a)!=stamp(z) or len(b)!=a.st_size:raise ValueError("changed original")
    return b
def ident(b):return {"bytes":len(b),"sha256":sha(b)}
def put(name,obj):
    b=(json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    path=OUT/name;fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        view=memoryview(b)
        while view:
            n=os.write(fd,view)
            if not 0<n<=len(view):raise OSError("incomplete readonly report write")
            view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    if raw(path)!=b:raise ValueError("readonly report bytes")
    return {"path":str(path),**ident(b)}
resource.setrlimit(resource.RLIMIT_CPU,(30,35));resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
OUT.mkdir(mode=0o700)
answer={"schema":"hepta.encoder-recovery.resolver-independent-readback.v2","status":"FAILED","original_root":str(ROOT),"original_job_id":JOB,"readonly":True,"network_calls":0,"candidate_imports":0,"model_imports":0,"science_calls":0}
try:
    texts={}
    for n,p in PINS.items():
        b=raw(ROOT/n)
        if ident(b)!=p:raise ValueError("pinned control identity: "+n)
        texts[n]=b
    obj={n:json.loads(b) for n,b in texts.items() if not n.endswith(".jsonl")}
    result,process,receipt,mf=(obj[n] for n in ("RESULT.json","PROCESS.json","RECEIPT.json","CONTROL_MANIFEST.json"))
    for o in (result,process,receipt):
        if o.get("status")!="PASSED" or o.get("role")!="resolve" or o.get("error") or o.get("finalization_errors") or o.get("model_imports")!=0 or o.get("science_calls")!=0:raise ValueError("complete original success fields")
    if result["actual_source_commit"]!=COMMIT or result["source_manifest_sha256"]!=MF or process["job_before"]!=JOB or process["job_after"]!=JOB or mf["finalization_errors"]:raise ValueError("source/job/manifest identity")
    if (ROOT/"FAILURE.json").exists():raise ValueError("unexpected original failure")
    members=mf["members"];actual={}
    for name,p in members.items():
        q=PurePosixPath(name)
        if q.is_absolute() or any(x in ("",".","..") for x in q.parts) or "\\" in name:raise ValueError("safe manifest path")
        b=raw(ROOT/name)
        if ident(b)!=p:raise ValueError("original member identity: "+name)
        actual[name]=ident(b)
    if len(members)!=52:raise ValueError("original complete control membership")
    source_mf=raw(ROOT/"source/SOURCE_MANIFEST.json")
    if sha(source_mf)!=MF:raise ValueError("source manifest")
    sources=json.loads(source_mf)["members"]
    for row in sources:
        if actual["source/"+row["path"]]!={"bytes":row["bytes"],"sha256":row["sha256"]}:raise ValueError("source closure")
    archive=ROOT/"CONTROL_ARCHIVE.original.zip";ab=raw(archive,268435456)
    if ident(ab)!=receipt["archive"]:raise ValueError("complete original archive identity")
    archive_members=[]
    with zipfile.ZipFile(archive) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        if len(names)!=len(set(names)) or set(names)!=set(members)|{"CONTROL_MANIFEST.json"} or z.testzip() is not None:raise ValueError("archive membership/CRC")
        for name in names:
            b=z.read(name)
            if b!=raw(ROOT/name):raise ValueError("archive/current original bytes")
            archive_members.append({"path":name,**ident(b)})
    events=[json.loads(line) for line in texts["JOURNAL.jsonl"].splitlines()]
    if [e["sequence"] for e in events]!=list(range(1,len(events)+1)) or len(events)!=39 or events[-1]["name"]!="role_finished" or events[-1]["data"]!={"passed":True,"error":None,"finalization_errors":[]}:raise ValueError("complete journal")
    wheels=obj["RESOLVED_WHEELS.json"];lock=json.loads(raw(ROOT/"source/RUNTIME_LOCK.original.json"));rows=wheels["wheels"]
    if len(rows)!=39 or len({r["filename"] for r in rows})!=39 or {r["name"]:r["version"] for r in rows}!=lock["packages"]:raise ValueError("fixed complete lock")
    if wheels["network_metadata_requests"]!=4 or wheels["reused_original_metadata_returns"]!=13 or wheels["logical_complete_metadata_returns"]!=17 or wheels["installed"] is not False:raise ValueError("actual resolver counts")
    answer.update(status="PASSED",original_control_pins=PINS,source_member_count=len(sources)+1,control_member_count=len(actual),control_members=actual,archive={"path":str(archive),**ident(ab)},archive_members=archive_members,whole_archive_crc_verified=True,whole_archive_and_disk_members_equal=True,journal_events=39,wheel_members=39,total_wheel_bytes=sum(r["bytes"] for r in rows),actual_new_metadata_requests=4,actual_reused_metadata_returns=13,original_role_wall_seconds=process["wall_seconds"],scope="No wheel installation or model load. Normal outer exit0 is independently observed outside this readback.")
except BaseException as exc:
    answer.update(error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()})
answer["readonly_wall_seconds"]=time.monotonic()-START
answer["readonly_job_id"]=os.environ.get("HEPTA_RUNTIME_JOB_ID")
rec=put("RESULT.json",answer)
print(json.dumps({"status":answer["status"],"result":rec},sort_keys=True))
raise SystemExit(0 if answer["status"]=="PASSED" else 1)
