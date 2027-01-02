"""Read/identity functions for one pinned saved archive; never execute its code."""
import hashlib
import io
import json
import math
import stat
import zipfile

OUTER_BYTES = 1592042
OUTER_SHA = "d91afbe430736aefd9d98c46ded79d2717832da2e1e4884a200edc813b292f93"
INNER_BYTES = 1158040
INNER_SHA = "b8fec41052bb0912e865ea48bf764624f435158ae336734f48ce0c7f149cb855"
RECORD_BYTES = 1834843
RECORD_SHA = "e8390d6b8192a60e0c33a113d63d2370ba1774b6171f930bf911ca2e9f0226da"
RUN = "wsp-bd719729-primary12-private-colab-v1"
MAX_RECORD = 2 << 20
INDEX_SHA = "6210692474221027bbcb026eeff5bbb31d4da72b78ed9721ff82f8bcacba3961"
INNER_MANIFEST_SHA = "c1a1ab3688d5f85c87a418702dee13e15d28a5dc11d9a4a93bc8a601830d71cf"
SOURCE_FREEZE_SHA = "27330b60f855400fccd0df2bf9b835ab25aa89e47534d4b367531e23e96af6bf"
ENTRY_SHA = "f13994cf1760bf0b4ec3b9a1d3e7d31172e8c725e6309beece522bde1ff3defe"
_STARTED = False

def need(ok, message):
    if not ok:
        raise ValueError(message)

def digest(raw):
    need(type(raw) is bytes,"Exact bytes")
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def json_object(raw):
    need(type(raw) is bytes and len(raw)<=MAX_RECORD,"Bounded JSON bytes")
    def pairs(items):
        out={}
        for key,value in items:
            need(key not in out,"Duplicate JSON key")
            out[key]=value
        return out
    def invalid(x):
        raise ValueError("Nonfinite JSON token")
    value=json.loads(raw,object_pairs_hook=pairs,parse_constant=invalid)
    stack=[(value,0)];nodes=0
    while stack:
        x,depth=stack.pop();nodes+=1
        need(depth<=32 and nodes<=250000,"Bounded saved JSON structure")
        if type(x) is dict:
            need(len(x)<=4096 and all(type(k) is str and len(k)<=512 for k in x),"JSON object keys")
            stack.extend((y,depth+1) for y in x.values())
        elif type(x) is list:
            need(len(x)<=4096,"JSON list cap")
            stack.extend((y,depth+1) for y in x)
        elif type(x) is str:
            need(len(x)<=200000,"Saved string cap")
        else:
            need(x is None or type(x) in (int,float,bool),"JSON scalar")
            need(type(x) is not float or math.isfinite(x),"Finite saved JSON float")
    return value

def closed_zip(raw, expected_count, byte_cap, due):
    need(type(raw) is bytes and len(raw)<=(2<<20),"Bounded immutable ZIP")
    out={}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        info=z.infolist()
        need(len(info)==expected_count,"Exact original member count")
        need(sum(x.file_size for x in info)<=byte_cap,"Expanded archive byte cap")
        for x in info:
            due()
            name=x.filename
            need(type(name) is str and 0<len(name)<=256 and not name.startswith("/") and
                 "\\" not in name and all(part not in ("",".","..") for part in name.split("/")),
                 "Safe original member name")
            need(name not in out and not x.is_dir() and
                 (x.external_attr>>16)==(stat.S_IFREG|0o600) and not(x.flag_bits&1),
                 "Unique regular0600 unencrypted member")
            need(0<=x.file_size<=MAX_RECORD,"Original per-member cap")
            body=z.read(x)
            need(len(body)==x.file_size,"Complete member; CRC checked by ZIP reader")
            out[name]=body
    return out

def verify_index(items, manifest_name, expected_hash):
    need(hashlib.sha256(items[manifest_name]).hexdigest()==expected_hash,"Pinned original index")
    manifest=json_object(items[manifest_name])
    listed=manifest.get("files")
    need(type(listed) is list and len(listed)==len(items)-1,"Index closure count")
    seen=set()
    for f in listed:
        need(type(f) is dict and set(f)=={"path","bytes","sha256"},"Original descriptor schema")
        name=f["path"]
        need(type(name) is str and name!=manifest_name and name in items and name not in seen,
             "Exact indexed member set")
        seen.add(name)
        need(digest(items[name])=={"bytes":f["bytes"],"sha256":f["sha256"]},"Indexed original bytes")
    need(seen==set(items)-{manifest_name},"No unindexed original member")
    return manifest

def read_saved_archive(raw, due):
    global _STARTED
    need(_STARTED is False,"No custody reentry")
    _STARTED=True
    need(callable(due),"Bound owner deadline callback")
    need(digest(raw)=={"bytes":OUTER_BYTES,"sha256":OUTER_SHA},"Fixed original failed-run archive")
    outer=closed_zip(raw,29,6<<20,due)
    index=verify_index(outer,"COMPLETE_INDEX.json",INDEX_SHA)
    need(index.get("schema")=="hepta.primary12-first-run-complete-failure-custody.v1" and
         index.get("original_science_failed") is True and
         index.get("normal_collection_and_owned_release_confirmed") is True and
         index.get("raw_record_count")==223,"Original failure/custody scope")
    ib=outer["normal_outputs/PRIMARY12_COMPLETE.private.zip"]
    need(digest(ib)=={"bytes":INNER_BYTES,"sha256":INNER_SHA},"Exact nested science archive")
    inner=closed_zip(ib,20,4<<20,due)
    manifest=verify_index(inner,"COMPLETE_MANIFEST.private.json",INNER_MANIFEST_SHA)
    need(manifest.get("status")=="failed" and manifest.get("execution_id")==RUN and
         manifest.get("journal_last_fsynced_records")==223 and
         manifest.get("journal_last_fsynced_prefix_bytes")==RECORD_BYTES and
         manifest.get("trailing_partial_record_possible") is False,
         "Original finite durable failure prefix")
    rb=inner["actual/PRIMARY12_RECORDS.private.jsonl"]
    need(rb==outer["normal_outputs/PRIMARY12_RECORDS.private.jsonl"] and
         digest(rb)=={"bytes":RECORD_BYTES,"sha256":RECORD_SHA},"Both copies of original223 records")
    sf=inner["inputs/SOURCE_FREEZE.json"]
    need(hashlib.sha256(sf).hexdigest()==SOURCE_FREEZE_SHA and
         hashlib.sha256(inner["source/primary12_colab.py"]).hexdigest()==ENTRY_SHA,"Original source bytes")
    frozen=json_object(sf)
    need(frozen.get("schema")=="hepta.primary12-private.source-freeze.v1" and
         frozen.get("execution_id")==RUN and
         digest(inner["source/primary12_colab.py"])==frozen.get("entry_source"),
         "Original source freeze entry")
    members=frozen.get("private_members")
    need(type(members) is dict and len(members)==12,"Original12 frozen members")
    for name,d in members.items():
        need(digest(inner["inputs/"+name])==d,"Frozen original private-source/input identity")
    lines=rb.splitlines(keepends=True)
    need(len(lines)==223,"Fixed record count")
    records=[];previous="0"*64
    for ordinal,line in enumerate(lines,1):
        due()
        need(line.endswith(b"\n") and 0<len(line)<=MAX_RECORD,"Complete bounded original record")
        item=json_object(line)
        need(type(item) is dict and set(item)=={
            "schema","execution_id","ordinal","previous_record_sha256","event","payload"} and
            item["schema"]=="hepta.primary12-private.event.v1" and item["execution_id"]==RUN and
            type(item["ordinal"]) is int and item["ordinal"]==ordinal and
            item["previous_record_sha256"]==previous,"Exact original hash-chain order")
        previous=hashlib.sha256(line).hexdigest()
        records.append(item)
    need(previous==manifest.get("journal_chain"),"Final raw record chain identity")
    need(records[-1]["event"]=="FAILURE" and not any(r["event"]=="RESULT" for r in records),
         "No invented overall success")
    summary=json_object(outer["normal_outputs/PRIMARY12_SUMMARY.json"])
    need(summary.get("status")=="failed" and summary.get("all_continuous_optima_verified") is False and
         summary.get("physical_candidates")==0 and summary.get("production_adoption") is False and
         summary.get("last_durable_records")==223,"Original failed summary unchanged")
    return records,{"schema":"hepta.primary12-hcsn.saved-byte-custody.v1",
        "outer_archive":digest(raw),"inner_archive":digest(ib),"raw_records":digest(rb),
        "zip_members_CRC_read":49,"index_member_hash_comparisons":47,
        "source_freeze_member_comparisons":12,"raw_chain_records":223,
        "source_freeze_sha256":SOURCE_FREEZE_SHA,"original_entry_sha256":ENTRY_SHA,
        "original_execution_status":"failed","original_final_chain":previous,
        "original_raw_input_to_domain_recomputed":False,"original_nested_training_archive_decoded":False,
        "original_programs_imported_or_executed":0}
