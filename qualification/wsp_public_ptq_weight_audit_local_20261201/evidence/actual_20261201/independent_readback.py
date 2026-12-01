"""Independent closed-byte readback; no NumPy, NPZ array decoding or quantizer."""
import base64
import binascii
import hashlib
import json
from pathlib import Path
import time
import zipfile

ROOT=Path("/tmp/hepta_public_ptq_weight_only_local_20261201_v1")
PREP=Path("/tmp/hepta_public_ptq_envelope_20261201_v1/prepared_local_v1")
EXPORT=Path("/tmp/hepta_public_ptq_weight_only_local_evidence_20261201_v1")
DEST=Path("/tmp/hepta_public_ptq_envelope_20261201_v1/readback")
PINS={
"local":(PREP/"LOCAL_RUN/LOCAL_WAIT4.json",982,"7499629521a15f465e6da8bc2afff5c84693a0e5c51e320d34ebd88c2bceb7f8"),
"owner":(ROOT/"owner/OWNER_FINAL.json",1283,"3856ef5f9de71d8cb23fdfd484bea611248bbe81ac4f0ea07e4e34f7411e7370"),
"outer":(EXPORT/"OUTER_RESULT.json",4701,"c72247b4198c0589aaa67f1025ceb0927d1f53551cab99e6bcfc61ac7a236350"),
"science":(ROOT/"owner/science/RESULT.json",2834,"d58ec5bad54cbc0cb8d149e92cb92f9b2e0f82574d82acdf824735def9082d4e")}
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def need(ok,why):
    if not ok:raise ValueError(why)
def write(name,obj):
    import os
    b=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with (DEST/name).open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    return pin(b)
def main():
    cpu=time.process_time();wall=time.monotonic()
    DEST.mkdir(mode=0o700)
    objects={};originals={}
    for n,(p,size,sha) in PINS.items():
        b=p.read_bytes();need(pin(b)=={"bytes":size,"sha256":sha},"initial saved whole "+n)
        originals[n]=pin(b);objects[n]=json.loads(b)
    local,owner,outer,science=(objects[n] for n in ("local","owner","outer","science"))
    need(local["qualified"] and local["reaped"] and local["exit_code"]==0 and local["complete_hierarchy_cost"],"local original exit/closure")
    need(owner["status"]=="SUCCEEDED" and owner["process"]["cleanup_certain"] and
         owner["process"]["all_children_absent_echild"] and not owner["process"]["unexpected_descendants"],"inner original closure")
    need(outer["qualified"] and outer["writer_closed"] and science["status"]=="COMPLETE","nested qualification")
    archive_path=ROOT/"owner/RESULTS.zip";whole=archive_path.read_bytes()
    ap={k:owner["archive"][k] for k in ("bytes","sha256")}
    need(pin(whole)==ap and pin((EXPORT/"RESULTS.zip").read_bytes())==ap,"owned and exported original ZIP")
    expected_names={"science/RETURNED_ARTIFACTS.jsonl","science/RESULT.json",
       "PROCESS_RESULT.json","STDOUT.log","STDERR.log","REQUEST.original.json",
       "SCIENTIFIC_PROTOCOL.original.json","OWNER_PROTOCOL.original.json"}
    with zipfile.ZipFile(archive_path) as z:
        info=z.infolist()
        need(len(info)==9 and set(z.namelist())==expected_names|{"ARTIFACT_MEMBERS.json"},"exact 9 archive members")
        need(len(set(z.namelist()))==len(info),"unique archive names")
        manifest=json.loads(z.read("ARTIFACT_MEMBERS.json"))
        need(set(manifest)==expected_names,"exact original manifest")
        members={}
        for i in info:
            b=z.read(i.filename)
            need(len(b)==i.file_size and binascii.crc32(b)&0xffffffff==i.CRC,"independent CRC/size")
            members[i.filename]=pin(b)
            if i.filename!="ARTIFACT_MEMBERS.json":
                need(pin(b)==manifest[i.filename],"member whole SHA")
                need(pin((ROOT/"owner"/i.filename).read_bytes())==manifest[i.filename],"local original member bytes")
        journal=z.read("science/RETURNED_ARTIFACTS.jsonl")
    j= science["journal"]
    need(not j["whole_file_may_have_unconfirmed_tail"] and len(journal)==j["bytes_fsynced"]
         and hashlib.sha256(journal).hexdigest()==j["sha256_fsynced_prefix"],"complete fsynced journal identity")
    records={};blobs=set();blob_counts={"original_bytes":0,"ndarray_original_words":0}
    blob_bytes={"original_bytes":0,"ndarray_original_words":0}
    def walk(v):
        if isinstance(v,dict):
            kind=v.get("type")
            if kind in blob_counts:
                b=base64.b64decode(v["base64"],validate=True)
                need(pin(b)=={"bytes":v["bytes"],"sha256":v["sha256"]},"full returned opaque artifact")
                if kind=="ndarray_original_words":
                    need(v["serialization"]=="C" and v["dtype"] in ("<f4","<i4"),"declared returned ndarray encoding")
                    size=4
                    for x in v["shape"]:
                        need(type(x) is int and x>=0,"declared array shape")
                        size*=x
                    need(size==len(b),"declared array extent")
                blobs.add((len(b),v["sha256"]));blob_counts[kind]+=1;blob_bytes[kind]+=len(b)
            else:
                for x in v.values():walk(x)
        elif isinstance(v,list):
            for x in v:walk(x)
    for sequence,line in enumerate(journal.splitlines(keepends=True)):
        need(line.endswith(b"\n"),"whole journal line")
        r=json.loads(line);need(r["sequence"]==sequence and r["name"] not in records,"ordered unique record sequence")
        walk(r["returned"]);records[r["name"]]=r["returned"]
    need(len(records)==j["records_fsynced"]==8893,"full original record count")
    p=json.loads((ROOT/"package/PROTOCOL.json").read_bytes())
    need(pin((ROOT/"package/PROTOCOL.json").read_bytes())==science["protocol"],"same frozen science")
    for name,q in p["source_files"].items():
        need((q["bytes"],q["sha256"]) in blobs and pin((ROOT/"package"/name).read_bytes())==q,"all original scientific source bytes")
    for name,q in p["original_inputs"].items():
        need((q["bytes"],q["sha256"]) in blobs and pin((ROOT/"inputs"/name).read_bytes())==q,"all original input bytes")
    expected_exact={f"EXACT_{layer}_{g}_{arm}" for layer,n in
        (("conv1",24),("conv2",128),("conv3",512),("conv4",1536),("fc",10))
        for g in range(n) for arm in ("RTN","P2_STORED","DET_CONV","DET_CONV_FC")}
    need({k for k in records if k.startswith("EXACT_")}==expected_exact,"8840 exact group-arm records")
    need(records["NUMERIC_BEFORE"]==records["NUMERIC_AFTER"],"saved numeric before/after")
    need(records["AUDIT_RETURNED"]==science["audit"],"saved final audit")
    exports=json.loads((EXPORT/"EXECUTION_MANIFEST.json").read_bytes())
    export_members={}
    for item in exports["files"]:
        path=Path("/tmp")/item["path"]
        need(path.parent==EXPORT,"fixed export parent")
        q={"bytes":item["bytes"],"sha256":item["sha256"]}
        need(pin(path.read_bytes())==q,"all outer export members")
        export_members[path.name]=q
    report={"schema":"hepta.ptq.independent-original-readback.v1","status":"COMPLETE",
      "source_ref":"2833abd746ee85fedb0506e6064891e22673d7d0",
      "request_id":local["request_id"],"original_results":originals,"archive":ap,
      "archive_members":members,"all_member_CRC_size_SHA":True,"all_local_original_members_equal":True,
      "outer_exports":export_members,"outer_manifest":pin((EXPORT/"EXECUTION_MANIFEST.json").read_bytes()),
      "journal":j,"full_blob_counts":blob_counts,"full_blob_bytes":blob_bytes,
      "exact_group_arm_records":len(expected_exact),"journal_records":len(records),
      "source_eight_and_three_inputs_covered":True,
      "saved_numeric_record_unchanged":True,"saved_audit_result_identity":True,
      "array_words_interpreted":0,"npz_arrays_decoded":0,"residuals_recomputed":0,
      "quantizer_or_model_calls":0,"new_science_dispatches":0,
      "provider_qualification":"Not applicable; original completion.provider text is inherited unused metadata.",
      "readback_cpu_before_final_write":time.process_time()-cpu,
      "readback_wall_before_final_write":time.monotonic()-wall,
      "unmeasured_tail":"readback result write/interpreter exit; separate from original science cost"}
    result_pin=write("INDEPENDENT_READBACK.json",report)
    print(json.dumps({"status":"COMPLETE","archive":ap,"members":len(members),
       "journal_records":len(records),"blobs":blob_counts,"receipt":result_pin,
       "readback_cpu":report["readback_cpu_before_final_write"],
       "readback_wall":report["readback_wall_before_final_write"]},sort_keys=True))
if __name__=="__main__":main()
