import hashlib,io,json,os,stat,sys,zipfile
from pathlib import Path
os.umask(0o077)
spec=json.load(sys.stdin)
root=Path(spec["output"])
assert root.is_absolute() and root.resolve()==root and not root.exists()
root.mkdir(mode=0o700)
def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"git_blob_sha1":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
def stamp(s):
    return s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns
def read(path):
    p=Path(path);s=p.lstat()
    assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=16777216 and p.resolve()==p
    with p.open("rb") as f:
        assert stamp(os.fstat(f.fileno()))==stamp(s)
        raw=f.read()
        assert stamp(os.fstat(f.fileno()))==stamp(s)
    assert stamp(p.lstat())==stamp(s) and len(raw)==s.st_size
    return raw
def exact(raw,pin):
    got=identity(raw)
    for k,v in pin.items():
        if k in got: assert got[k]==v,(k,got[k],v)
    return got
def save(name,raw):
    p=root/name;p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with p.open("xb") as f:
        assert f.write(raw)==len(raw);f.flush();os.fsync(f.fileno())
    assert read(p)==raw
    return identity(raw)
def encoded(x):
    return (json.dumps(x,sort_keys=True,indent=2)+"\n").encode()
def archive(raw,expected,label):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist();names=[x.filename for x in infos]
        assert len(names)==len(set(names)) and set(names)==set(expected),(label,len(names))
        assert len(names)<=1024 and sum(x.file_size for x in infos)<=16777216
        out={};ids={}
        for inf in infos:
            name=inf.filename
            assert not name.startswith("/") and "\\" not in name and all(x not in ("",".","..") for x in name.split("/"))
            assert not inf.is_dir() and not inf.flag_bits&1 and not stat.S_ISLNK(inf.external_attr>>16)
            payload=z.read(inf);ids[name]=exact(payload,expected[name]);out[name]=payload
        assert sum(len(v) for v in out.values())==sum(x.file_size for x in infos)
    return out,ids
def native(s,r,job):
    assert s["job_id"]==job and r["job_id"]==job and s["state"]=="succeeded" and s["exit_code"]==0
    assert s["output_complete"] and s["output_durable"] and s["terminal_publication_confirmed"]
    assert not s["automatic_retry"] and not s["timed_out"] and not s["cancelled"]
    for stream in ("stdout","stderr"):
        x=r[stream];assert x["offset"]==0 and x["eof"] and x["next_offset"]==x["size"]
        b=bytes.fromhex(x["bytes_hex"]);assert b==x["text"].encode() and len(b)==x["size"]
        assert s["log_bytes"][stream]["seen"]==s["log_bytes"][stream]["stored"]==len(b)
        assert not s["log_truncated"][stream] and s["log_synced"][stream] and s["log_errors"][stream] is None
    assert r["stderr"]["text"]==""
native(spec["lp_status"],spec["lp_read"],"1a2a494a283-d253-159a2")
lp=Path(spec["lp_root"])
terminal_raw=read(lp/"CONTROL_TERMINAL.json")
exact(terminal_raw,spec["lp_terminal_pin"])
t=json.loads(terminal_raw)
assert t==json.loads(spec["lp_read"]["stdout"]["text"]) and t["passed"] and t["finalization_complete"] and not t["hold_runtime"]
assert t["process_absence_established"] and t["child_real_exit_code"]==0 and t["retained_child_files"]==230 and t["completed_cases"]==10
assert t["preexecution_commit"]=="89a3759591ad7d8516a66223c1e7bd3c59fbcb56"
assert not (lp/"FINALIZATION_FAILURE.private.json").exists()
manifest_raw=read(lp/"CONTROL_FILE_MANIFEST.json")
exact(manifest_raw,{"bytes":60026,"sha256":"5432bc4737bd93704ca8b569c9cea720f60ea94913fd18f9e0d00506ebc24a40"})
manifest=json.loads(manifest_raw)
expected=dict(manifest["files"]);expected["CONTROL_FILE_MANIFEST.json"]=identity(manifest_raw)
zipraw=read(lp/"QUALIFICATION_ORIGINALS.private.zip")
lp_zip=exact(zipraw,{"bytes":956089,"sha256":"e9e60b887d892a6dc7864f3a14dd15476aec01449a9088f745775e6183d652dd"})
words,lp_ids=archive(zipraw,expected,"LP")
assert len(words)==368 and sum(map(len,words.values()))==2869170
for name,raw in words.items(): assert read(lp/name)==raw
actual={p.relative_to(lp).as_posix() for p in lp.rglob("*") if p.is_file()}
assert actual==set(words)|{"QUALIFICATION_ORIGINALS.private.zip","CONTROL_TERMINAL.json"},sorted(actual-set(words))
pairs=[("CONTROLLER_SOURCE_IDENTITIES_BEFORE.json","CONTROLLER_SOURCE_IDENTITIES_AFTER.json"),("ORIGINAL_SOURCE_IDENTITIES_BEFORE.json","ORIGINAL_SOURCE_IDENTITIES_AFTER.json"),("STAGED_SOURCE_IDENTITIES_BEFORE.json","STAGED_SOURCE_IDENTITIES_AFTER.json"),("CHILD_OUTPUT/SOURCE_IDENTITIES_BEFORE.json","CHILD_OUTPUT/SOURCE_IDENTITIES_AFTER.json")]
for a,b in pairs: assert json.loads(words[a])==json.loads(words[b]),a
child_names=[n for n in words if n.startswith("CHILD_OUTPUT/")]
assert len(child_names)==230
lp_result={"schema":"LP-original-root-collection-v1","passed":True,"archive":lp_zip,"archive_members":len(words),"raw_bytes":sum(map(len,words.values())),"child_members":len(child_names),"full_CRC_SHA_namespace_current_raw_verified":True,"four_source_before_after_maps_identical":True,"native_exit":0,"child_exit":0,"groups":10,"terminal":t,"qualification_content":json.loads(words["CHILD_OUTPUT/QUALIFICATION_CONTENT.json"]),"child_terminal":json.loads(words["CHILD_OUTPUT/TERMINAL.json"]),"completion_check":json.loads(words["CHILD_COMPLETION_CHECK.json"]),"solver_or_qualification_rerun":False,"independent_optimality_reproof":False}
native(spec["heldout_status"],spec["heldout_read"],"1a2a48b3994-d253-15883")
hm=spec["heldout_identities"]
operator_raw=read(spec["operator_zip"])
assert operator_raw==read(spec["operator_copy"])
op_id=exact(operator_raw,hm["container_files"]["operator_originals.zip"])
op,op_ids=archive(operator_raw,hm["operator_members"],"heldout operator")
innerraw=op["INDEPENDENT_AUDIT.originals.zip"]
assert innerraw==read(spec["audit_zip"])
inner_id=exact(innerraw,hm["container_files"]["independent_audit.zip"])
inner,inner_ids=archive(innerraw,hm["independent_audit_members"],"heldout independent")
originalraw=inner["ORIGINAL_QUALIFICATION.zip"]
assert originalraw==read(spec["qualification_zip"])
original_id=exact(originalraw,hm["container_files"]["original_qualification.zip"])
original,original_ids=archive(originalraw,hm["original_qualification_members"],"heldout original qualification")
assert len(op)==19 and len(inner)==31 and len(original)==200
assert sum(map(len,op.values()))==729968 and sum(map(len,inner.values()))==724605 and sum(map(len,original.values()))==1657465
assert json.loads(op["native_status.original.json"])==spec["heldout_status"]
assert op["stdout.original.txt"]==spec["heldout_read"]["stdout"]["text"].encode() and op["stderr.original.txt"]==b""
summary=json.loads(inner["PUBLIC_SUMMARY_CANDIDATE.json"])
assert summary["passed"]
heldout_result={"schema":"heldout-qualification-independent-original-root-collection-v1","passed":True,"operator_archive":op_id,"independent_archive":inner_id,"original_qualification_archive":original_id,"operator_members":len(op),"independent_members":len(inner),"original_members":len(original),"two_complete_operator_copies_byte_identical":True,"nested_archives_equal_standalone_originals":True,"all_nested_CRC_SHA_git_blob_namespace_verified":True,"native_exit":0,"native_logs_exact":True,"independent_summary":summary,"model_or_qualification_or_evaluation_replayed":False,"checker_authored_after_result":True}
files={}
for name,raw in {"ROOT_COLLECTION_SOURCE.py":spec["source"].encode(),"LP_ROOT_COLLECTION.json":encoded(lp_result),"HELDOUT_ROOT_COLLECTION.json":encoded(heldout_result),"LP_EVERY_MEMBER_IDENTITY.json":encoded(lp_ids),"HELDOUT_EVERY_MEMBER_IDENTITY.json":encoded({"operator":op_ids,"independent":inner_ids,"original":original_ids}),"ROOT_INPUT_OBSERVATIONS.private.json":encoded({k:v for k,v in spec.items() if k!="source"}),"LP_NATIVE_STATUS.observed.json":encoded(spec["lp_status"]),"LP_NATIVE_STDOUT.original.txt":spec["lp_read"]["stdout"]["text"].encode(),"LP_NATIVE_STDERR.original.txt":b""}.items():files[name]=save(name,raw)
print(json.dumps({"passed":True,"lp_members":368,"heldout_nested_members":[19,31,200],"no_scientific_rerun":True,"files":files},sort_keys=True))
