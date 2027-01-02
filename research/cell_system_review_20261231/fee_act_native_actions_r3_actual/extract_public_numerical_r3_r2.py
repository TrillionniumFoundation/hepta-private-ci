"""Exact-copy public numerical extraction from one immutable ACT R3 artifact.
No compiler, reference algorithm, model, or native candidate is executed.
"""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import resource
import signal
import sys
import zipfile
ARTIFACT = {"bytes":27185033,"sha256":"55263669feb918e4f730870e853bfbb1b1bfe5ef12cf7d68cbe41e0584fe12ae"}
INNER = {"bytes":22547665,"sha256":"054c9ccd0d29f997b68958f5f419b9e6a75f7b402d572da815e89b3eac76cd5b"}
def pin(b):
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def strict(b):
    def pairs(rows):
        d={}
        for k,v in rows:
            assert k not in d
            d[k]=v
        return d
    def bad(v):
        raise ValueError(v)
    return json.loads(b,object_pairs_hook=pairs,parse_constant=bad)
def enc(x):
    return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def save(p,b):
    with p.open("xb") as f:
        f.write(b);f.flush();os.fsync(f.fileno())
def main():
    resource.setrlimit(resource.RLIMIT_CPU,(15,20))
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(32<<20,32<<20))
    signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.alarm(30)
    base,out=Path(sys.argv[1]),Path(sys.argv[2]);out.mkdir(mode=0o700)
    raw=(base/"ACTIONS_ARTIFACT_R3.original.zip").read_bytes()
    assert pin(raw)==ARTIFACT
    files,originals,redactions={},{},{}
    with zipfile.ZipFile(io.BytesIO(raw)) as outer:
        assert outer.testzip() is None
        ns=[n for n in outer.namelist() if n.endswith("-artifact/native/CLOSED_RAW.zip")]
        assert len(ns)==1
        prefix=ns[0][:-len("native/CLOSED_RAW.zip")]
        inner_raw=outer.read(ns[0]);assert pin(inner_raw)==INNER
        with zipfile.ZipFile(io.BytesIO(inner_raw)) as inner:
            assert inner.testzip() is None
            counts={}
            for phase in ("intent","return"):
                wanted=({"expected_record_sha256","group","layout","ordinal","owned_before_hex","ranges"}
                    if phase=="intent" else {"expected_record_sha256","native_elapsed_ns","ordinal","owned_after_hex","return_code"})
                ordinal=0
                for shard in range(17):
                    name=f"child/calls/{phase}_{shard:02d}.jsonl"
                    b=inner.read(name);assert len(b)<=1<<20 and b.endswith(b"\n")
                    rows=b.splitlines();assert len(rows)==(512 if shard<16 else 441)
                    for line in rows:
                        o=strict(line);assert set(o)==wanted
                        assert type(o["ordinal"]) is int and o["ordinal"]==ordinal
                        assert re.fullmatch("[0-9a-f]{64}",o["expected_record_sha256"])
                        for h in o["owned_before_hex" if phase=="intent" else "owned_after_hex"]:
                            assert type(h) is str and len(h)%2==0 and re.fullmatch("[0-9a-f]*",h)
                        if phase=="intent":
                            assert re.fullmatch("[a-z0-9_]+",o["group"])
                            assert o["layout"] in ("disjoint","source_output_overlap")
                            assert type(o["ranges"]) is list and len(o["ranges"])==3
                            for r in o["ranges"]:
                                assert set(r)=={"allocation","length","offset"}
                                assert all(type(v) is int and v>=0 for v in r.values())
                        else:
                            assert type(o["return_code"]) is int and 0<=o["return_code"]<1<<64
                            assert type(o["native_elapsed_ns"]) is int and o["native_elapsed_ns"]>=0
                        ordinal+=1
                    files["calls/"+name.rsplit("/",1)[1]]=b;originals[name]=pin(b)
                assert ordinal==8633;counts[phase]=ordinal
            for n,target in [("RESULT.json","original/NATIVE_RESULT_R3.json"),
                ("child/RESULT.json","original/NATIVE_CHILD_RESULT_R3.json"),
                ("CHILD_TERMINATION.private.json","original/NATIVE_CHILD_TERMINATION_R3.json"),
                ("COMPILER_CALLS.json","original/OFFICIAL_CALLS_R3.json")]:
                b=inner.read(n);assert len(b)<65536
                files[target]=b;originals[n]=pin(b)
            core=inner.read("original_inputs/inputs/fee_aware_act.hepta")
            assert pin(core)=={"bytes":79438,"sha256":"243e6b8e156c09d95667b3de11500d7ba73d576188a126145e80e0d069ceb174"}
            save(out/"QUALIFIED_CORE_R1.hepta",core)
        for n,target in [("native/FINAL.json","original/NATIVE_FINAL_R3.json"),
            ("control/commands/saved_reader.stdout","original/SAVED_READER_STDOUT_R3.json")]:
            b=outer.read(prefix+n);files[target]=b;originals[n]=pin(b)
        for n,target,remove in [
            ("saved_reader/SAVED_REVIEW_RESULT_R3.json","SAVED_REVIEW_RESULT_R3.public.json",["actions","original_systemd_invocation"]),
            ("control/IN_JOB_CLOSURE_R3.json","IN_JOB_CLOSURE_R3.public.json",["actions"]),
            ("ARTIFACT_CUSTODY_R3.json","ARTIFACT_CUSTODY_R3.public.json",["actions"])]:
            b=outer.read(prefix+n);o=strict(b)
            for k in remove:assert k in o;del o[k]
            projected=enc(o);save(out/target,projected)
            redactions[target]={"original":pin(b),"removed_top_level_fields":remove,"remaining_values_preserved":True,"public":pin(projected)}
    b=(base/"external_review_r0/EXTERNAL_REVIEW_RESULT_R3.private.json").read_bytes();o=strict(b)
    remove=["run_id","job_id","artifact_id","authority_input_pins"]
    for k in remove:assert k in o;del o[k]
    projected=enc(o);save(out/"EXTERNAL_ORIGINAL_REVIEW_R3.public.json",projected)
    redactions["EXTERNAL_ORIGINAL_REVIEW_R3.public.json"]={"original":pin(b),"removed_top_level_fields":remove,"remaining_values_preserved":True,"public":pin(projected)}
    files["original/EXTERNAL_READER_STDOUT_R3.json"]=(base/"EXTERNAL_REVIEW.stdout").read_bytes()
    for n,b in files.items():
        if n.startswith("original/"):
            assert all(s not in b.decode() for s in ("/home/","/workspace/","/tmp/","InvocationID","operation_key","run_id","job_id","download_url","http://","https://"))
    manifest={"schema":"fee-act.public-numerical-raw.r3","files":{n:pin(b) for n,b in sorted(files.items())},
        "all_records_copied_byte_for_byte":True,"intent_records":counts["intent"],"return_records":counts["return"],
        "original_archive":INNER,"candidate_calls":0,"reference_calls":0}
    mr=enc(manifest);archive=out/"PUBLIC_NUMERICAL_RAW_R3.zip"
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for n,b in sorted(files.items()):
            info=zipfile.ZipInfo(n,(2027,1,2,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
            z.writestr(info,b,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
        info=zipfile.ZipInfo("PUBLIC_MANIFEST_R3.json",(2027,1,2,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
        z.writestr(info,mr,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    with archive.open("rb") as f:os.fsync(f.fileno());zr=f.read()
    with zipfile.ZipFile(io.BytesIO(zr)) as z:
        assert z.testzip() is None
        assert set(z.namelist())==set(files)|{"PUBLIC_MANIFEST_R3.json"}
        for n,b in files.items():assert z.read(n)==b
    save(out/"PUBLIC_MANIFEST_R3.json",mr)
    save(out/"REDACTION_AND_ORIGINAL_BINDING_R3.json",enc({"schema":"fee-act.public-projection-binding.r3",
        "original_artifact":ARTIFACT,"original_archive":INNER,"projections":redactions,"raw_original_member_pins":originals,
        "records_not_reserialized":True,"private_originals_retained":True,"new_native_calls":0,"new_reference_calls":0}))
    result={"status":"passed","scope":"Read-only exact-copy extraction and public projection; not another native/reference qualification.",
        "original_artifact":ARTIFACT,"original_archive":INNER,"public_archive":pin(zr),"public_members":len(files)+1,
        "payload_members":len(files),"payload_bytes":sum(len(b) for b in files.values()),"intent_records":counts["intent"],
        "return_records":counts["return"],"all_original_capture_bytes_preserved":True,"whole_original_numerical_results_preserved":True,
        "new_native_calls":0,"new_reference_calls":0}
    result["public_storage_revision"]="r2-deterministic-manifest-after-executor-reset"
    result["prior_derivative_zip_not_claimed_recovered"]={"bytes":1293634,"sha256":"cfa02d8ec42d68bc981a2ef930c42328e55cee5ee21b8650a8e56320a8d85050"}
    save(out/"PUBLIC_EXTRACTION_RESULT_R3.json",enc(result))
    fd=os.open(out,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
    print(json.dumps(result,sort_keys=True))
if __name__=="__main__":
    main()
