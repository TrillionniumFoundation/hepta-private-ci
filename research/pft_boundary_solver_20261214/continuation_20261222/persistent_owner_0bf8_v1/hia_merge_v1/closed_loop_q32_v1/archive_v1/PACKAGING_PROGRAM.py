import sys,json,pathlib,hashlib,time,tarfile,gzip,io,traceback
wall0=time.perf_counter();cpu0=time.process_time()
p=json.load(sys.stdin);base=pathlib.Path(p["base"]);out=base/"archive_v1"
out.mkdir(exist_ok=False)
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(v):return (json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
def put(path,b):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as f:f.write(b)
entries=[];contents={};original_pins={}
def add_file(name,path,expected_sha=None,expected_size=None):
    if pathlib.PurePosixPath(name).is_absolute() or ".." in pathlib.PurePosixPath(name).parts:raise RuntimeError("unsafe archive name")
    if name in contents:raise RuntimeError("duplicate archive name")
    if not path.is_file() or path.is_symlink():raise RuntimeError("not ordinary source: "+str(path))
    b=path.read_bytes();s=sha(b)
    if expected_sha is not None and s!=expected_sha:raise RuntimeError("source SHA mismatch: "+str(path))
    if expected_size is not None and len(b)!=expected_size:raise RuntimeError("source byte mismatch: "+str(path))
    entries.append({"path":name,"bytes":len(b),"sha256":s,"source_path":str(path),"origin":"read_only_original"})
    contents[name]=b;original_pins[str(path)]=(len(b),s)
try:
    sf=json.loads((base/"FROZEN.json").read_text())
    rf=json.loads((base/"serialization_recovery_v1"/"FROZEN.json").read_text())
    if sf!=p["original_frozen"] or rf!=p["recovery_frozen"]:raise RuntimeError("freeze identity mismatch")
    add_file("science/FROZEN.json",base/"FROZEN.json","0a2b9294e43d00fd3c1642f09f92f30a333c9897d56ba361e2f900d6ef978294",860)
    for name,digest in sf["files"].items():add_file("science/source/"+name,base/"source"/name,digest)
    for item in p["refs"]["inputs"]:add_file("science/inputs/"+item["name"],base/"inputs"/item["name"],item["sha256"],item["bytes"])
    for item in p["refs"]["owner_sources"]:add_file("science/owner_source/"+item["name"],base/"owner_source"/item["name"],item["sha256"],item["bytes"])
    n=p["refs"]["native"];add_file("science/native/"+n["name"],pathlib.Path(n["rog_path"]),n["sha256"],n["bytes"])
    original_results=base/"results_v1"
    add_file("original_results/EXECUTION.json",original_results/"EXECUTION.json",p["original_execution_sha256"],6988)
    ex=json.loads(contents["original_results/EXECUTION.json"])
    expected={"EXECUTION.json"}|{x["path"] for x in ex["artifacts"]}
    found={x.relative_to(original_results).as_posix() for x in original_results.rglob("*") if x.is_file()}
    if found!=expected:raise RuntimeError("original result file set differs: "+repr(sorted(found^expected)))
    for item in ex["artifacts"]:add_file("original_results/"+item["path"],original_results/item["path"],item["sha256"],item["bytes"])
    recovery=base/"serialization_recovery_v1"
    add_file("recovery/FROZEN.json",recovery/"FROZEN.json","3221e3004b329afcdd020f419ca850e0eac422a395db69f71064085eade2d2c6",335)
    for name,digest in rf["files"].items():add_file("recovery/source/"+name,recovery/"source"/name,digest)
    found_recovery={x.relative_to(recovery/"results_v1").as_posix() for x in (recovery/"results_v1").rglob("*") if x.is_file()}
    if found_recovery!={x["name"] for x in p["recovery_results"]}:raise RuntimeError("recovery result file set differs")
    for item in p["recovery_results"]:add_file("recovery/results/"+item["name"],recovery/"results_v1"/item["name"],item["sha256"],item["bytes"])
    for name,text in p["extras"].items():
        if pathlib.PurePosixPath(name).is_absolute() or ".." in pathlib.PurePosixPath(name).parts or name in contents:raise RuntimeError("unsafe extra archive name")
        b=text.encode("utf-8");put(out/"extras"/name,b)
        contents[name]=b;entries.append({"path":name,"bytes":len(b),"sha256":sha(b),"source_path":str(out/"extras"/name),"origin":"persisted_control_plane_or_derived_summary"})
    manifest={"schema":"pft.hia.closed-loop-q32.full-archive.v1","scientific_freeze":sf["git_commit"],"serialization_recovery_freeze":rf["git_commit"],"original_wrapper_state":"failed","original_wrapper_exit_code":1,"recovery_state":"succeeded","recovery_exit_code":0,"numerical_execution_in_this_packaging":False,"entries":sorted(entries,key=lambda x:x["path"]),"manifest_scope":"Lists every payload file; ARCHIVE_MANIFEST.json itself is included in tar but excluded from its own recursive entry list. Original invalid partial JSON is archived as exact raw bytes.","raw_payload_bytes":sum(x["bytes"] for x in entries)}
    mb=enc(manifest);put(out/"ARCHIVE_MANIFEST.json",mb);contents["ARCHIVE_MANIFEST.json"]=mb
    archive=out/"CLOSED_LOOP_FULL_ARCHIVE.tar.gz"
    with archive.open("xb") as raw:
        with gzip.GzipFile(filename="",mode="wb",fileobj=raw,compresslevel=9,mtime=0) as gz:
            with tarfile.open(fileobj=gz,mode="w|") as tf:
                for name in sorted(contents):
                    b=contents[name];info=tarfile.TarInfo(name);info.size=len(b);info.mode=0o600;info.mtime=0;info.uid=0;info.gid=0;info.uname="";info.gname=""
                    tf.addfile(info,io.BytesIO(b))
    with tarfile.open(archive,"r:gz") as tf:
        members=tf.getmembers()
        if {x.name for x in members}!=set(contents) or len(members)!=len(contents):raise RuntimeError("tar member mismatch")
        for m in members:
            if not m.isfile() or tf.extractfile(m).read()!=contents[m.name]:raise RuntimeError("tar raw-byte mismatch")
    for path,(size,digest) in original_pins.items():
        b=pathlib.Path(path).read_bytes()
        if len(b)!=size or sha(b)!=digest:raise RuntimeError("original changed during packaging")
    ab=archive.read_bytes()
    result={"schema":"pft.hia.closed-loop-q32.packaging-receipt.v1","status":"succeeded","directory":str(out),"archive":{"path":str(archive),"bytes":len(ab),"sha256":sha(ab),"payload_entries":len(entries),"tar_entries":len(contents),"raw_payload_bytes":manifest["raw_payload_bytes"]},"manifest":{"path":str(out/"ARCHIVE_MANIFEST.json"),"bytes":len(mb),"sha256":sha(mb)},"source_files_checked_before_and_after":len(original_pins),"original_results_exact_file_set":len(expected),"recovery_results_exact_file_set":len(found_recovery),"archive_member_bytes_verified":True,"original_files_unchanged":True,"model_execution_calls":0,"native_execution_calls":0,"gradient_evaluations":0,"wall_seconds_through_verification":time.perf_counter()-wall0,"cpu_seconds_through_verification":time.process_time()-cpu0,"scope":"Read-only exact-byte collection, hashing, deterministic tar/gzip and member verification. Timer begins after interpreter startup and excludes final receipt write, supervisor and later transfer. No scientific or saved-verifier re-execution."}
    put(out/"PACKAGING_RECEIPT.json",enc(result));print(json.dumps(result,sort_keys=True),flush=True)
except Exception as exc:
    fail={"schema":"pft.hia.closed-loop-q32.packaging-failure.v1","error_type":type(exc).__name__,"error":str(exc),"wall_seconds":time.perf_counter()-wall0,"cpu_seconds":time.process_time()-cpu0,"traceback":traceback.format_exc(),"no_automatic_retry":True}
    put(out/"PACKAGING_ERROR.json",enc(fail));print(json.dumps(fail),flush=True);raise
