"""Verify received original bytes only; no project import or scientific recomputation."""
import hashlib,json,stat,zlib
from pathlib import Path

BASE=Path(__file__).resolve().parent
OUT=BASE/"actual_run_01"
REMOTE="/home/qian-qi/HeptaRuntimeTasks/ndu-fixed677d-promise-real-tree-v1/run_01/"
PREEXISTING={"RESULT.json","ARTIFACT_MANIFEST.json","process_receipt.json","runtime_resources.json","verification.json"}
PRIOR_PREFIX={(n,0) for n in ["evidence/catalog_hidden_J_all_A.json.gz","evidence/catalog_hidden_J_p64.json.gz"]+
              ["graphs/column_%02d.json.gz"%i for i in range(6)]}
def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
def stamp(s):
    return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink)
def read(path):
    assert path.is_file() and not path.is_symlink(),str(path)
    before=path.stat();raw=path.read_bytes();after=path.stat()
    assert stat.S_ISREG(before.st_mode) and stamp(before)==stamp(after) and len(raw)==before.st_size,str(path)
    return raw
def require(got,pin):
    for k in ("bytes","sha256","git_blob"):
        if k in pin:assert got[k]==pin[k],(k,got,pin)
def member(path):
    return {"local_path":str(path),**identity(read(path))}
session_raw=read(BASE/"CHILD_READBACK_SESSION.json")
session=json.loads(session_raw)
collection_raw=read(BASE/"actual_carrier/COLLECTION.json")
require(identity(collection_raw),session["collection"])
collection=json.loads(collection_raw)
expected=collection["files"]
assert len(expected)==44 and sum(v["bytes"] for v in expected.values())==17987471
assert collection["complete"] is True and collection["service_client_exit"]==0
namespace={p.relative_to(OUT).as_posix() for p in OUT.rglob("*") if p.is_file()}
assert namespace==set(expected),(namespace^set(expected))
whole={}
file_pins=[]
for name,pin in sorted(expected.items()):
    assert ".." not in Path(name).parts and not Path(name).is_absolute()
    path=OUT/name;raw=read(path);got=identity(raw);require(got,pin)
    whole[name]=raw;file_pins.append({"name":name,"local_path":str(path),**got})
manifest=json.loads(whole["ARTIFACT_MANIFEST.json"])
assert manifest["complete"] is True and manifest["manifest_excludes_itself"] is True
assert manifest["expected_success_file_count_including_manifest"]==44
assert len(manifest["files"])==43
m={x["name"]:x for x in manifest["files"]}
assert len(m)==43 and set(m)==set(expected)-{"ARTIFACT_MANIFEST.json"}
assert sum(x["bytes"] for x in m.values())==manifest["total_before_manifest"]
for name,pin in m.items():require(identity(whole[name]),pin)
decoded=[]
for i in range(22):
    name="graphs/column_%02d.json.gz"%i;pin=m[name]["decoded"]
    decoder=zlib.decompressobj(31)
    raw=decoder.decompress(whole[name],pin["bytes"]+1)
    assert decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,name
    raw+=decoder.flush()
    got=identity(raw);require(got,pin)
    decoded.append({"name":name,"decoded":got,"single_gzip_member_complete":True,
                    "decoded_bytes_not_parsed_as_scientific_data":True})
assert {k for k,v in m.items() if "decoded" in v}=={r["name"] for r in decoded}
chunk_keys=set();versions={};chunk_metadata=[];chunk_groups={}
for path in sorted((BASE/"readback_chunks").rglob("*.json")):
    if not path.is_file():continue
    name=path.parent.relative_to(BASE/"readback_chunks").as_posix()
    assert name in expected,name
    data=read(path);item=json.loads(data);offset=item["offset"]
    assert type(offset)is int and offset>=0 and offset%65536==0
    assert path.name==f"{offset:09d}.json" and (name,offset) not in chunk_keys
    assert item["path"]==REMOTE+name and item["size"]==expected[name]["bytes"]
    raw=read(path.with_suffix(".bin"))
    assert 0<len(raw)<=65536 and item["next_offset"]==offset+len(raw)<=item["size"]
    assert item["chunk_sha256"]==hashlib.sha256(raw).hexdigest()
    assert item["eof"]==(item["next_offset"]==item["size"])
    assert item["eof"] or len(raw)==65536
    assert whole[name][offset:item["next_offset"]]==raw
    assert versions.setdefault(name,item["version"])==item["version"]
    assert isinstance(item["version"],str) and item["version"]
    chunk_keys.add((name,offset));chunk_groups.setdefault(name,set()).add(offset)
    chunk_metadata.append({"name":name,"offset":offset,"metadata":member(path)})
for name,offsets in chunk_groups.items():
    assert offsets==set(range(0,expected[name]["bytes"],65536)),name
assert set(expected)-set(chunk_groups)==PREEXISTING
assert len(chunk_keys)==299
records=BASE/"readback_receiver_records"
normal_keys=set();transport_errors=[];normal_count=0;record_pins=[]
for path in sorted(records.glob("*.json")):
    record_pins.append(member(path))
for path in sorted(records.glob("*.transport.json")):
    row=json.loads(read(path));attempt=row["attempt_id"];request=row["request"]
    assert path.name==f"{attempt:06d}.transport.json"
    assert request["host"]=="desktop" and request["path"].startswith(REMOTE)
    name=request["path"][len(REMOTE):];offset=request["offset"]
    assert name in expected and request["limit"]==65536
    assert 0<=offset<expected[name]["bytes"] and offset%65536==0
    plan=records/(f"{attempt:06d}.request.json")
    if plan.exists():
        planned=json.loads(read(plan))
        assert planned["attempt_id"]==attempt and planned["request"]==request
        assert planned["maximum_parallel_reads"]==2
    if not row["normal_tool_response"]:
        assert not (records/(f"{attempt:06d}.local_accept.json")).exists()
        transport_errors.append({"record":member(path),"original_record":row})
        continue
    normal_count+=1;key=(name,offset)
    assert key in chunk_keys and key not in normal_keys
    normal_keys.add(key)
    meta=json.loads(read(BASE/"readback_chunks"/name/(f"{offset:09d}.json")))
    assert row["returned_chunk_metadata"]==meta
    if offset:assert request["expected_version"]==meta["version"]
    terminal=json.loads(read(records/(f"{attempt:06d}.local_accept.json")))
    assert terminal["returncode"]==0 and terminal["stderr"]==""
    accepted=json.loads(terminal["stdout"])
    assert accepted["chunk_verified"] is True and accepted["name"]==name
    assert accepted["offset"]==offset and accepted["version"]==meta["version"]
assert normal_count==len(normal_keys)==291
assert chunk_keys-normal_keys==PRIOR_PREFIX
for path in records.glob("*.request.json"):
    planned=json.loads(read(path))
    assert (records/(f'{planned["attempt_id"]:06d}.transport.json')).exists(),path
controls={
    "QUEUE.json":"4a4b731ff1d77c87dddbd35098ad1be099a2a34e3c12dd9ea0554448a1df7e74",
    "DELIVERY.json":"b3615ea1707d161398e8c82b481a08ea0e39b9ac6ee1785f593ef6a223893af1",
    "ADDENDUM_QUEUE.json":"6077d1d75327153930f222f0542c479fd90e6338d068f1b6784a84c022c04cc4",
    "ADDENDUM_DELIVERY.json":"c9f98837632b3f6d4dd96abf5ca278f13ddd266e91ee45eed1a8e49da044f65d"}
control_pins=[]
for name,digest in controls.items():
    p=BASE.parent/"publication_tangent_runtime_audit_v1"/name;pin=member(p)
    assert pin["sha256"]==digest,name
    control_pins.append(pin)
report={
    "schema":"hepta.promise-tree.all-original-bytes-received-by-child.v1",
    "state":"ALL44_ORIGINAL_FILES_AND22_DECODED_GRAPH_IDENTITIES_VERIFIED_BY_CHILD",
    "receiver":"/root/promise_finalize_v3","ROOT_final_review_required":True,
    "scientific_job_reexecuted":False,"scientific_results_independently_recomputed":False,
    "process_start_HIA_model_or_ref_calls":0,"file_count":44,"file_bytes":17987471,
    "collection":member(BASE/"actual_carrier/COLLECTION.json"),"manifest":next(x for x in file_pins if x["name"]=="ARTIFACT_MANIFEST.json"),
    "all43_manifest_member_identities_equal":True,"all44_collection_size_SHA256_equal":True,
    "whole_file_identities":file_pins,"decoded_graph_count":22,
    "decoded_graph_bytes":sum(x["decoded"]["bytes"] for x in decoded),
    "all22_decoded_byte_SHA256_Git_pins_equal":True,"decoded_graph_identities":decoded,
    "only_graph_bytes_decompressed_no_scientific_JSON_evaluation":True,
    "preexisting_ROOT_complete_files":sorted(PREEXISTING),"ROOT_initial_offset0_chunks":8,
    "child_new_normal_chunk_reads":291,"all_received_chunk_metadata_verified":299,
    "chunk_versions":versions,"all_chunk_version_chains_consistent":True,
    "chunk_metadata_identities":chunk_metadata,"receiver_record_identities":record_pins,
    "transport_error_count":len(transport_errors),"transport_error_originals":transport_errors,
    "concurrency_change":member(BASE/"CHILD_READBACK_CONCURRENCY_CHANGE.json"),
    "unreturned_responses_at_concurrency_change_not_claimed_as_success_or_failure":True,
    "frozen_publication_controls_unchanged":control_pins,
    "receiver_helpers":[member(BASE/n) for n in ("accept_readback.py","receive_child_chunk.py","register_readback_batch.py","verify_readback_bytes.py")],
    "session":member(BASE/"CHILD_READBACK_SESSION.json"),
    "final_verification_scope":"Local original bytes, fixed manifest, decoded graph byte identities, stored chunk/version/transport evidence only.",
    "scientific_success_scope_remains_that_of_original_ROOT_job":True
}
raw=(json.dumps(report,ensure_ascii=False,indent=2)+"\n").encode()
target=BASE/"ROOT_READBACK_COMPLETE.json"
if target.exists():assert target.read_bytes()==raw
else:
    with target.open("xb") as stream:assert stream.write(raw)==len(raw)
print(json.dumps({"report":member(target),"complete_files":44,"complete_bytes":17987471,
                  "decoded_graphs":22,"decoded_graph_bytes":report["decoded_graph_bytes"],
                  "normal_new_reads":291,"transport_errors":len(transport_errors),"ROOT_final_review_required":True}))
